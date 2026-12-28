using UnrealBuildTool;
public class GenesisAAAEditorTarget : TargetRules {
    public GenesisAAAEditorTarget(TargetInfo Target) : base(Target) {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V5;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("GenesisAAA");
    }
}
