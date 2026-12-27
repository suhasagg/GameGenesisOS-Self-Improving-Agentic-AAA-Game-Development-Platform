#include "GenesisFaceComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"
#include "Modules/ModuleManager.h"
IMPLEMENT_MODULE(FDefaultModuleImpl, GenesisFace)
UGenesisFaceComponent::UGenesisFaceComponent() { PrimaryComponentTick.bCanEverTick = true; }
bool UGenesisFaceComponent::LoadTrackJson(const FString& Json) {
    if(Json.Len()>32*1024*1024 || ChannelMap.IsEmpty()) return false;
    TSet<FName> Targets;
    for(const auto& Pair:ChannelMap) { if(Pair.Key.IsNone()||Pair.Value.IsNone()||Targets.Contains(Pair.Value)) return false; Targets.Add(Pair.Value); }
    TSharedPtr<FJsonObject> Root;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json),Root)||!Root.IsValid()) return false;
    FString Schema;
    if(!Root->TryGetStringField(TEXT("schema"),Schema)||Schema!=TEXT("genesis.face.v1")) return false;
    const TArray<TSharedPtr<FJsonValue>>* List=nullptr;
    if(!Root->TryGetArrayField(TEXT("frames"),List)||!List||List->IsEmpty()||List->Num()>72000) return false;
    TArray<FGenesisFrame> Candidate; Candidate.Reserve(List->Num());
    int32 Last=-1;
    for(const auto& Value:*List) {
        if(!Value.IsValid()||Value->Type!=EJson::Object) return false;
        const auto Obj=Value->AsObject(); double Time=0;
        const TSharedPtr<FJsonObject>* Weights=nullptr;
        if(!Obj->TryGetNumberField(TEXT("time_ms"),Time)||!FMath::IsFinite(Time)||Time<0||Time>MAX_int32||Time!=FMath::FloorToDouble(Time)||Time<=Last||!Obj->TryGetObjectField(TEXT("weights"),Weights)||!Weights||!Weights->IsValid()) return false;
        FGenesisFrame Frame; Frame.TimeMs=static_cast<int32>(Time);
        for(const auto& Pair:(*Weights)->Values) {
            if(!ChannelMap.Contains(FName(*Pair.Key))) continue; // only explicit allow-listed targets
            double W=0;
            if(!Pair.Value.IsValid()||!Pair.Value->TryGetNumber(W)||!FMath::IsFinite(W)) return false;
            Frame.Weights.Add(FName(*Pair.Key),FMath::Clamp(static_cast<float>(W),0.f,1.f));
        }
        Candidate.Add(MoveTemp(Frame)); Last=static_cast<int32>(Time);
    }
    StopTrack(); Frames=MoveTemp(Candidate); return true;
}
void UGenesisFaceComponent::SetExpression(const TMap<FName,float>& Curves) {
    if(!FaceMesh) return;
    for(const auto& Pair:ChannelMap) {
        float W=Curves.FindRef(Pair.Key);
        FaceMesh->SetMorphTarget(Pair.Value,FMath::IsFinite(W)?FMath::Clamp(W,0.f,1.f):0.f);
    }
}
void UGenesisFaceComponent::PlayTrack() {
    if(Frames.IsEmpty()) return;
    FrameIndex=0; ElapsedMs=Frames[0].TimeMs; bPlaying=true; SetExpression(Frames[0].Weights);
}
void UGenesisFaceComponent::StopTrack() { bPlaying=false; SetExpression(TMap<FName,float>()); }
void UGenesisFaceComponent::TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* Fn) {
    Super::TickComponent(DeltaTime,TickType,Fn); if(!bPlaying||Frames.IsEmpty()) return;
    ElapsedMs+=FMath::Max(0.f,DeltaTime)*1000.f;
    while(FrameIndex+1<Frames.Num()&&Frames[FrameIndex+1].TimeMs<=ElapsedMs) ++FrameIndex;
    if(FrameIndex+1>=Frames.Num()) { SetExpression(Frames.Last().Weights); bPlaying=false; return; }
    const auto& A=Frames[FrameIndex]; const auto& B=Frames[FrameIndex+1]; const float Alpha=FMath::Clamp((ElapsedMs-A.TimeMs)/float(B.TimeMs-A.TimeMs),0.f,1.f);
    TMap<FName,float> Interpolated;
    for(const auto& Pair:ChannelMap) Interpolated.Add(Pair.Key,FMath::Lerp(A.Weights.FindRef(Pair.Key),B.Weights.FindRef(Pair.Key),Alpha));
    SetExpression(Interpolated);
}
