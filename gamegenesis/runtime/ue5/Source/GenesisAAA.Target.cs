using UnrealBuildTool;
public class GenesisAAATarget : TargetRules {
    public GenesisAAATarget(TargetInfo Target) : base(Target) {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V5;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("GenesisAAA");
    }
}
