using UnrealBuildTool;

public class AetherboundWorldBuilder : ModuleRules
{
    public AetherboundWorldBuilder(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "UnrealEd", "Slate", "SlateCore", "InputCore", "ToolMenus", "AssetRegistry", "Json", "NavigationSystem", "ApplicationCore", "PropertyEditor", "AnimationBlueprintLibrary"
        });
    }
}
