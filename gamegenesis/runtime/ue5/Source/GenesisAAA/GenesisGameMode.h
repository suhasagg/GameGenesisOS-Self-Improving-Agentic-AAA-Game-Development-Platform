#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/Character.h"
#include "GameFramework/HUD.h"
#include "GenesisGameMode.generated.h"
class USpringArmComponent;
class UCameraComponent;
class UStaticMeshComponent;
class USkeletalMeshComponent;

UCLASS()
class GENESISAAA_API AGenesisPawn : public ACharacter {
    GENERATED_BODY()
public:
    AGenesisPawn();
    virtual void BeginPlay() override;
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
private:
    UPROPERTY() TObjectPtr<USpringArmComponent> Arm;
    UPROPERTY() TObjectPtr<UCameraComponent> Camera;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> Proxy;
    UPROPERTY() TObjectPtr<AActor> Visual;
    void Forward(float V); void Right(float V);
    void Turn(float V); void Look(float V);
    void Interact(); void Attack(); void Heal();
};

UCLASS()
class GENESISAAA_API AGenesisHUD : public AHUD {
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};

USTRUCT()
struct FGenesisEnemy {
    GENERATED_BODY()
    UPROPERTY() TObjectPtr<AActor> Actor;
    int32 HP=65;
    int32 Damage=10;
    float Cooldown=0;
};

UCLASS()
class GENESISAAA_API AGenesisGameMode : public AGameModeBase {
    GENERATED_BODY()
public:
    AGenesisGameMode();
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    void Interact(APawn* Pawn);
    void Attack(APawn* Pawn);
    void Heal();
    FString StatusText() const;
    int32 Stage=0, Health=100, MaxHealth=100, Kits=1, Damage=35, HealAmount=40;
    bool bRelic=false;
private:
    UPROPERTY() TArray<FGenesisEnemy> Enemies;
    UPROPERTY() TMap<FName,TObjectPtr<AActor>> Objectives;
    UPROPERTY() TArray<TObjectPtr<AActor>> Gates;
    UPROPERTY() TObjectPtr<AActor> GuideVisual;
    TArray<FString> Lines, Emotions, ObjectiveText;
    FString Message;
    int32 Dialogue=-1;
    float AttackCooldown=0;
    void SetGuideExpression(const FString& Emotion);
    AActor* NearObjective(APawn* Pawn, FName Key) const;
};
