using UnrealBuildTool;
public class GenesisFace : ModuleRules {
    public GenesisFace(ReadOnlyTargetRules Target) : base(Target) {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[] {"Core", "CoreUObject", "Engine"});
        PrivateDependencyModuleNames.AddRange(new string[] {"Json", "JsonUtilities"});
    }
}
