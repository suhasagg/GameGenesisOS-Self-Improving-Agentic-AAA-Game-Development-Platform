using UnrealBuildTool;
public class GenesisAAA : ModuleRules {
    public GenesisAAA(ReadOnlyTargetRules Target) : base(Target) {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[] {"Core","CoreUObject","Engine","InputCore"});
        PrivateDependencyModuleNames.AddRange(new string[] {"Json","JsonUtilities"});
    }
}
