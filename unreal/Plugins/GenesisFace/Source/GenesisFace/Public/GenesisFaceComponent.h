#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GenesisFaceComponent.generated.h"
class USkeletalMeshComponent;
USTRUCT()
struct FGenesisFrame {
    GENERATED_BODY()
    int32 TimeMs = 0;
    TMap<FName,float> Weights;
};
UCLASS(ClassGroup=(Animation), meta=(BlueprintSpawnableComponent))
class GENESISFACE_API UGenesisFaceComponent : public UActorComponent {
    GENERATED_BODY()
public:
    UGenesisFaceComponent();
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Genesis") TObjectPtr<USkeletalMeshComponent> FaceMesh;
    // Explicit mapping from canonical channels into your custom skeletal mesh's morph target names.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Genesis") TMap<FName,FName> ChannelMap;
    UFUNCTION(BlueprintCallable, Category="Genesis") bool LoadTrackJson(const FString& Json);
    UFUNCTION(BlueprintCallable, Category="Genesis") void PlayTrack();
    UFUNCTION(BlueprintCallable, Category="Genesis") void StopTrack();
    UFUNCTION(BlueprintCallable, Category="Genesis") void SetExpression(const TMap<FName,float>& Curves);
    virtual void TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* ThisTickFunction) override;
private:
    TArray<FGenesisFrame> Frames;
    float ElapsedMs = 0;
    int32 FrameIndex = 0;
    bool bPlaying = false;
};
