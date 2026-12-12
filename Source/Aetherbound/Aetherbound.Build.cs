using UnrealBuildTool;
using System.IO;
using System.Linq;

public class Aetherbound : ModuleRules
{
    public Aetherbound(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "AIModule", "AnimationCore", "ApplicationCore", "AssetRegistry", "Niagara", "Projects", "UMG", "JRPGUI", "Slate", "SlateCore" });
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "GameplayTags", "NavigationSystem",
            "AdvancedInteractionSystem", "CometforgeNPC"
        });

        string projectPlugins = Path.Combine(Target.ProjectFile?.Directory.FullName ?? ModuleDirectory, "Plugins");
        string engineMarketplace = Path.Combine(EngineDirectory, "Plugins", "Marketplace");
        foreach (var (plugin, definition) in new[] {
            ("MeleeTrace", "AB_WITH_MELEE_TRACE"),
            ("AdvancedInventorySystem", "AB_WITH_ADVANCED_INVENTORY")
        })
        {
            bool enabled = !Target.DisablePlugins.Contains(plugin) &&
                new[] { projectPlugins, engineMarketplace }.Any(root => Directory.Exists(root) &&
                    Directory.EnumerateFiles(root, plugin + ".uplugin", SearchOption.AllDirectories).Any());
            PrivateDefinitions.Add(definition + "=" + (enabled ? "1" : "0"));
            if (enabled)
            {
                PrivateDependencyModuleNames.Add(plugin);
            }
        }

        if (Target.Platform == UnrealTargetPlatform.Win64 && Target.Type == TargetType.Editor)
        {
            // An installed engine plugin's receipt points at the engine binaries.
            // Stage its bundled, delay-independent imports beside the project module.
            string cometforgeDescriptor = new[] { projectPlugins, engineMarketplace }
                .Where(Directory.Exists)
                .SelectMany(root => Directory.EnumerateFiles(root, "CometforgeNPC.uplugin", SearchOption.AllDirectories))
                .FirstOrDefault();
            if (cometforgeDescriptor != null)
            {
                string nativeLibraries = Path.Combine(Path.GetDirectoryName(cometforgeDescriptor),
                    "Source", "ThirdParty", "LlamaCpp", "Binaries", "Win64");
                foreach (string library in new[] { "ggml-base.dll", "ggml-cpu.dll", "ggml-vulkan.dll", "ggml.dll", "llama.dll" })
                {
                    RuntimeDependencies.Add("$(BinaryOutputDir)/" + library, Path.Combine(nativeLibraries, library));
                }
            }
        }
    }
}
