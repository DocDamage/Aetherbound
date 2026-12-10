using UnrealBuildTool;

public class Aetherbound : ModuleRules
{
    public Aetherbound(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "AIModule", "AnimationCore", "ApplicationCore", "Projects", "UMG" });
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "GameplayTags", "NavigationSystem"
        });
    }
}
