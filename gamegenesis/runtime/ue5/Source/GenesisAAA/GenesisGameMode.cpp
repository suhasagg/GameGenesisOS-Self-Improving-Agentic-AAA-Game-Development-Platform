#include "GenesisGameMode.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/ConstructorHelpers.h"

AGenesisPawn::AGenesisPawn() {
    GetCapsuleComponent()->InitCapsuleSize(34.f,88.f);
    bUseControllerRotationYaw=false;
    GetCharacterMovement()->bOrientRotationToMovement=true;
    GetCharacterMovement()->RotationRate=FRotator(0,540,0);
    GetCharacterMovement()->MaxWalkSpeed=550;
    Arm=CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraArm"));
    Arm->SetupAttachment(RootComponent); Arm->TargetArmLength=490; Arm->SetRelativeLocation(FVector(0,0,65)); Arm->bUsePawnControlRotation=true;
    Camera=CreateDefaultSubobject<UCameraComponent>(TEXT("Camera")); Camera->SetupAttachment(Arm,USpringArmComponent::SocketName);
    Proxy=CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PreviewBody")); Proxy->SetupAttachment(RootComponent);
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Shape(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
    if(Shape.Succeeded()) Proxy->SetStaticMesh(Shape.Object);
    Proxy->SetRelativeScale3D(FVector(.65,.65,1.7)); Proxy->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}
void AGenesisPawn::BeginPlay() {
    Super::BeginPlay();
    for(TActorIterator<AActor> It(GetWorld());It;++It) if(It->ActorHasTag(TEXT("GenesisHeroVisual"))) {
        Visual=*It; Visual->SetActorEnableCollision(false);
        Visual->AttachToActor(this,FAttachmentTransformRules::SnapToTargetNotIncludingScale);
        Visual->SetActorRelativeLocation(FVector(0,0,-88)); Visual->SetActorRelativeRotation(FRotator::ZeroRotator);
        Proxy->SetVisibility(false);break;
    }
}
void AGenesisPawn::SetupPlayerInputComponent(UInputComponent* Input) {
    Super::SetupPlayerInputComponent(Input);
    Input->BindAxis("MoveForward",this,&AGenesisPawn::Forward); Input->BindAxis("MoveRight",this,&AGenesisPawn::Right);
    Input->BindAxis("Turn",this,&AGenesisPawn::Turn);Input->BindAxis("LookUp",this,&AGenesisPawn::Look);
    Input->BindAction("Jump",IE_Pressed,this,&ACharacter::Jump);Input->BindAction("Jump",IE_Released,this,&ACharacter::StopJumping);
    Input->BindAction("Interact",IE_Pressed,this,&AGenesisPawn::Interact);Input->BindAction("Attack",IE_Pressed,this,&AGenesisPawn::Attack);Input->BindAction("Heal",IE_Pressed,this,&AGenesisPawn::Heal);
}
void AGenesisPawn::Forward(float V) {if(Controller)AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::X),V);}
void AGenesisPawn::Right(float V) {if(Controller)AddMovementInput(FRotationMatrix(FRotator(0,Controller->GetControlRotation().Yaw,0)).GetUnitAxis(EAxis::Y),V);}
void AGenesisPawn::Turn(float V){AddControllerYawInput(V);}
void AGenesisPawn::Look(float V){AddControllerPitchInput(V);}
void AGenesisPawn::Interact(){if(auto* G=GetWorld()->GetAuthGameMode<AGenesisGameMode>())G->Interact(this);}
void AGenesisPawn::Attack(){if(auto* G=GetWorld()->GetAuthGameMode<AGenesisGameMode>())G->Attack(this);}
void AGenesisPawn::Heal(){if(auto* G=GetWorld()->GetAuthGameMode<AGenesisGameMode>())G->Heal();}
AGenesisGameMode::AGenesisGameMode(){
    PrimaryActorTick.bCanEverTick=true;DefaultPawnClass=AGenesisPawn::StaticClass();HUDClass=AGenesisHUD::StaticClass();
}
void AGenesisGameMode::BeginPlay(){
    Super::BeginPlay();
    TSharedPtr<FJsonObject> Root; FString Raw;
    const FString Path=FPaths::ProjectContentDir()/TEXT("GenesisData/production.json");
    if(!FFileHelper::LoadFileToString(Raw,*Path)||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw),Root)||!Root.IsValid()){
        Message=TEXT("Missing generated production data"); return;
    }
    const TSharedPtr<FJsonObject>* Game=nullptr;
    if(!Root->TryGetObjectField(TEXT("game"),Game)||!Game||!Game->IsValid())return;
    auto Config=*Game;
    auto Player=Config->GetObjectField(TEXT("player"));MaxHealth=Player->GetIntegerField(TEXT("max_hp"));Health=MaxHealth;Damage=Player->GetIntegerField(TEXT("attack_damage"));HealAmount=Player->GetIntegerField(TEXT("heal_amount"));
    for(const auto& V:Config->GetArrayField(TEXT("objectives")))ObjectiveText.Add(V->AsString());
    const auto Guide=Config->GetObjectField(TEXT("guide"));
    for(const auto& V:Guide->GetArrayField(TEXT("dialogue"))){auto O=V->AsObject();Lines.Add(O->GetStringField(TEXT("line")));Emotions.Add(O->GetStringField(TEXT("emotion")));}
    TMap<FName,FGenesisEnemy> Specs;
    for(const auto& V:Config->GetArrayField(TEXT("enemies"))){auto O=V->AsObject();FGenesisEnemy E;E.HP=O->GetIntegerField(TEXT("hp"));E.Damage=O->GetIntegerField(TEXT("damage"));Specs.Add(FName(*O->GetStringField(TEXT("id"))),E);}
    for(TActorIterator<AActor> It(GetWorld());It;++It){
        AActor* A=*It;
        if(A->ActorHasTag(TEXT("GenesisGate")))Gates.Add(A);
        if(A->ActorHasTag(TEXT("GenesisGuideVisual")))GuideVisual=A;
        if(A->ActorHasTag(TEXT("GenesisObjective")))for(FName Key:{FName("beacon"),FName("guide"),FName("relic"),FName("extract")})if(A->ActorHasTag(Key))Objectives.Add(Key,A);
        if(A->ActorHasTag(TEXT("GenesisEnemy")))for(auto& Pair:Specs)if(A->ActorHasTag(Pair.Key)){Pair.Value.Actor=A;Enemies.Add(Pair.Value);}
    }
    Message=(Objectives.Num()==4 && Enemies.Num()==Specs.Num() && Gates.Num()>0)?TEXT("Follow the signal beacon"):TEXT("Level binding incomplete; rebuild the map");
}
AActor* AGenesisGameMode::NearObjective(APawn* P,FName Key)const {
    const auto* A=Objectives.Find(Key);
    return P && A && IsValid(A->Get()) && FVector::Dist(P->GetActorLocation(),(*A)->GetActorLocation())<235 ? A->Get():nullptr;
}
void AGenesisGameMode::SetGuideExpression(const FString& Emotion) {
    if(!IsValid(GuideVisual)||!GuideVisual->ActorHasTag(TEXT("GenesisCanonicalRig")))return;
    TArray<USkeletalMeshComponent*> Meshes;GuideVisual->GetComponents<USkeletalMeshComponent>(Meshes);
    for(auto* Face:Meshes){
        Face->ClearMorphTargets();
        if(Emotion==TEXT("joy")){Face->SetMorphTarget(TEXT("mouthSmileLeft"),.9f);Face->SetMorphTarget(TEXT("mouthSmileRight"),.9f);}
        if(Emotion==TEXT("fear")){Face->SetMorphTarget(TEXT("browInnerUp"),.75f);Face->SetMorphTarget(TEXT("eyeWideLeft"),.8f);Face->SetMorphTarget(TEXT("eyeWideRight"),.8f);Face->SetMorphTarget(TEXT("jawOpen"),.3f);}
    }
}
void AGenesisGameMode::Interact(APawn* Pawn){
    if(Health<=0||Stage>=5)return;
    if(Stage==0&&NearObjective(Pawn,TEXT("beacon"))){Stage=1;Message=TEXT("Signal triangulated");}
    else if(Stage==1&&NearObjective(Pawn,TEXT("guide"))){
        if(++Dialogue<Lines.Num()){Message=Lines[Dialogue]+TEXT(" [E: continue]");SetGuideExpression(Emotions[Dialogue]);}
        else {Stage=2;Dialogue=-1;SetGuideExpression(TEXT("neutral"));for(AActor* G:Gates)if(IsValid(G)){G->SetActorHiddenInGame(true);G->SetActorEnableCollision(false);}Message=TEXT("Clearance granted");}
    }else if(Stage==3&&NearObjective(Pawn,TEXT("relic"))){Stage=4;bRelic=true;Message=TEXT("Relic secured");}
    else if(Stage==4&&NearObjective(Pawn,TEXT("extract"))){Stage=5;Message=TEXT("MISSION COMPLETE");}
}
void AGenesisGameMode::Attack(APawn* Pawn){
    if(Stage!=2||Health<=0||AttackCooldown>0||!Pawn)return;
    AttackCooldown=.45f; FGenesisEnemy* Best=nullptr;float Dist=220;
    for(auto& E:Enemies)if(E.HP>0&&IsValid(E.Actor)){const float D=FVector::Dist(Pawn->GetActorLocation(),E.Actor->GetActorLocation());if(D<Dist){Best=&E;Dist=D;}}
    if(!Best)return; Best->HP=FMath::Max(0,Best->HP-Damage);
    if(!Best->HP){Best->Actor->SetActorHiddenInGame(true);Best->Actor->SetActorEnableCollision(false);}
    if(!Enemies.IsEmpty()&&!Enemies.ContainsByPredicate([](const FGenesisEnemy& E){return E.HP>0;})){Stage=3;Message=TEXT("All guardians disabled");}
}
void AGenesisGameMode::Heal(){if(Health>0&&Health<MaxHealth&&Kits>0){--Kits;Health=FMath::Min(MaxHealth,Health+HealAmount);}}
void AGenesisGameMode::Tick(float Dt){
    Super::Tick(Dt);AttackCooldown=FMath::Max(0.f,AttackCooldown-Dt);
    if(Stage!=2||Health<=0)return;
    const auto* Pawn=UGameplayStatics::GetPlayerPawn(this,0);if(!Pawn)return;
    for(auto& E:Enemies)if(E.HP>0&&IsValid(E.Actor)){
        FVector D=Pawn->GetActorLocation()-E.Actor->GetActorLocation();D.Z=0;const float Len=D.Size();E.Cooldown=FMath::Max(0.f,E.Cooldown-Dt);
        if(Len<900&&Len>125)E.Actor->AddActorWorldOffset(D.GetSafeNormal()*FMath::Min(225*Dt,Len-125),true);
        if(Len<165&&E.Cooldown<=0){E.Cooldown=1.15f;Health=FMath::Max(0,Health-E.Damage);}
    }
}
FString AGenesisGameMode::StatusText()const {
    const FString Objective=Health<=0?TEXT("EXPEDITION FAILED"):Stage>=5?TEXT("MISSION COMPLETE"):ObjectiveText.IsValidIndex(Stage)?ObjectiveText[Stage]:TEXT("Missing objective data");
    return FString::Printf(TEXT("Relic Signal   |   Objective %d / 5   |   HP %d/%d   |   Medkits %d\n%s\n%s\nWASD / mouse - Move   E - Interact   F - Attack   H - Heal"),FMath::Min(Stage+1,5),Health,MaxHealth,Kits,*Objective,*Message);
}
void AGenesisHUD::DrawHUD(){
    Super::DrawHUD();if(!Canvas||!GEngine)return;
    if(auto* G=GetWorld()->GetAuthGameMode<AGenesisGameMode>())DrawText(G->StatusText(),FLinearColor::White,24,24,GEngine->GetMediumFont(),1.1f);
}
