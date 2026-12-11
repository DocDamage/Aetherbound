#include "ABGearAppearance.h"

#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

namespace
{
struct FSignatureWeapon
{
    const TCHAR* Mesh;
    float Length;
    EABGearGrip Grip;
    float BackClearance;
};

const FSignatureWeapon* Signature(FName Warrior)
{
    static const TMap<FName, FSignatureWeapon> Weapons = {
        {TEXT("DragonMaster"), {TEXT("RailSpear"), 157.0f, EABGearGrip::TwoHanded, 25.0f}},
        {TEXT("ArmedTurtle"), {TEXT("RiveterAxe"), 84.0f, EABGearGrip::Paired, 48.0f}},
        {TEXT("GalanMonster"), {TEXT("FoundryHammer"), 120.0f, EABGearGrip::TwoHanded, 33.0f}},
        {TEXT("Panda"), {TEXT("WayfarerSword"), 96.0f, EABGearGrip::Paired, 27.0f}},
        {TEXT("GodBeing"), {TEXT("ConductorStaff"), 132.0f, EABGearGrip::TwoHanded, 24.0f}},
    };
    return Weapons.Find(Warrior);
}

UStaticMesh* LoadWeapon(const TCHAR* Root, const TCHAR* Name)
{
    return TSoftObjectPtr<UStaticMesh>(FSoftObjectPath(FString::Printf(TEXT("%s/%s/SM_%s.SM_%s"),
        Root, Name, Name, Name))).LoadSynchronous();
}

constexpr const TCHAR* ShopStock = TEXT("/Game/Aetherbound/World/Ironreach/ShopStock");
constexpr const TCHAR* Imported = TEXT("/Game/Aetherbound/Marketplace/Equipment");

FVector MeshAxis(const FBoxSphereBounds& Bounds, bool bShield)
{
    FVector Axis = FVector::ZeroVector;
    const FVector Extent = Bounds.BoxExtent;
    const int32 Index = bShield ?
        (Extent.X <= Extent.Y && Extent.X <= Extent.Z ? 0 : (Extent.Y <= Extent.Z ? 1 : 2)) :
        (Extent.X >= Extent.Y && Extent.X >= Extent.Z ? 0 : (Extent.Y >= Extent.Z ? 1 : 2));
    Axis[Index] = 1.0;
    return Axis;
}

FName ChestBone(const USkeletalMeshComponent& Mesh)
{
    for (int32 Index = 0; Index < Mesh.GetNumBones(); ++Index)
    {
        const FName Bone = Mesh.GetBoneName(Index);
        if (Bone.ToString().EndsWith(TEXT("Spine2"), ESearchCase::IgnoreCase))
        {
            return Bone;
        }
    }
    return NAME_None;
}
}

FABWeaponVisual ABGearAppearance::Primary(FName Warrior, FName Equipped)
{
    const FSignatureWeapon* Base = Signature(Warrior);
    if (!Base)
    {
        return {};
    }
    const FABGearItem* Item = ABPartyGear::Find(Equipped);
    const bool bHasEquippedWeapon = Item && Item->CanEquip(Warrior) && Item->IsWeapon();
    const EABGearGrip Grip = bHasEquippedWeapon ? Item->Grip : Base->Grip;
    const float Length = Grip == EABGearGrip::TwoHanded && Base->Grip != EABGearGrip::TwoHanded ? 140.0f : Base->Length;
    if (bHasEquippedWeapon && !Item->SourceMesh.IsNone())
    {
        if (UStaticMesh* Mesh = LoadWeapon(Imported, *Item->SourceMesh.ToString()))
        {
            return {Mesh, Length, Grip};
        }
    }
    if (Grip == EABGearGrip::TwoHanded)
    {
        const TCHAR* Heavy = Warrior == TEXT("ArmedTurtle") ? TEXT("Ancient_Battleaxe") :
            Warrior == TEXT("Panda") ? TEXT("Frozen_Dragonblade") : nullptr;
        if (Heavy)
        {
            if (UStaticMesh* Mesh = LoadWeapon(Imported, Heavy))
            {
                return {Mesh, 140.0f, Grip};
            }
        }
    }
    return {LoadWeapon(ShopStock, Base->Mesh), Length, Grip};
}

FABWeaponVisual ABGearAppearance::Secondary(FName Warrior, FName Equipped)
{
    const FABGearItem* Item = ABPartyGear::Find(Equipped);
    if (!Item || !Item->CanEquip(Warrior))
    {
        return {};
    }
    if (Item->IsShield())
    {
        if (!Item->SourceMesh.IsNone())
        {
            if (UStaticMesh* Mesh = LoadWeapon(Imported, *Item->SourceMesh.ToString()))
            {
                return {Mesh, 55.0f, EABGearGrip::Shield};
            }
        }
        return {LoadWeapon(Imported, TEXT("KnightShield")), 55.0f, EABGearGrip::Shield};
    }
    FABWeaponVisual Visual = Primary(Warrior, Equipped);
    Visual.Length *= 0.84f;
    return Visual;
}

void ABGearAppearance::Stow(USkeletalMeshComponent& Wearer, TObjectPtr<UStaticMeshComponent>& Component,
    FName Name, FName Warrior, const FABWeaponVisual& Weapon, bool bOffHand, bool bPaired)
{
    const FSignatureWeapon* Base = Signature(Warrior);
    if (!Weapon.Mesh || !Base)
    {
        if (Component)
        {
            Component->SetVisibility(false);
            Component->SetStaticMesh(nullptr);
        }
        return;
    }

    const FName Chest = ChestBone(Wearer);
    if (!Component)
    {
        Component = NewObject<UStaticMeshComponent>(Wearer.GetOwner(), Name);
        Component->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Component->SetCanEverAffectNavigation(false);
        Component->SetGenerateOverlapEvents(false);
        Component->bDisallowNanite = true;
        Component->RegisterComponent();
    }
    Component->AttachToComponent(&Wearer, FAttachmentTransformRules::KeepWorldTransform, Chest);
    Component->SetStaticMesh(Weapon.Mesh);
    Component->SetVisibility(true);

    const FBoxSphereBounds Bounds = Weapon.Mesh->GetBounds();
    const bool bShield = Weapon.Grip == EABGearGrip::Shield;
    const FVector Forward = Wearer.GetComponentQuat().GetAxisY();
    const FVector Right = FVector::CrossProduct(FVector::UpVector, Forward);
    const FVector ChestPoint = Wearer.GetSocketLocation(Chest);
    const double Side = bOffHand ? -1.0 : 1.0;
    const FVector Center = ChestPoint - Forward * (Base->BackClearance + (bShield ? 10.0 : 0.0))
        + Right * (bPaired ? Side * 19.0 : 8.0) + FVector::UpVector * (bShield ? -13.0 : -8.0);
    const FVector Direction = bShield ? -Forward :
        (FVector::UpVector + Right * (Side * (bPaired ? 0.22 : 0.43))).GetSafeNormal();
    const double Scale = Weapon.Length / FMath::Max(2.0 * Bounds.BoxExtent.GetMax(), 1.0);
    const FQuat Rotation = FQuat::FindBetweenNormals(MeshAxis(Bounds, bShield), Direction);
    Component->SetWorldTransform(FTransform(Rotation,
        Center - Rotation.RotateVector(Bounds.Origin * Scale), FVector(Scale)));
}

void ABGearAppearance::HoldOffHand(UStaticMeshComponent& Component, FVector Wrist, FVector Forward, bool bShield)
{
    const FBoxSphereBounds Bounds = Component.GetStaticMesh()->GetBounds();
    const FVector Scale = Component.GetComponentScale();
    const FVector Axis = MeshAxis(Bounds, bShield);
    const FVector Direction = bShield ? Forward : (Forward + FVector::UpVector * 0.34).GetSafeNormal();
    const FQuat Rotation = FQuat::FindBetweenNormals(Axis, Direction);
    const FVector Grip = Bounds.Origin - Axis * (Bounds.BoxExtent | Axis) * (bShield ? 0.35 : 0.64);
    Component.SetWorldLocationAndRotation(Wrist - Rotation.RotateVector(Grip * Scale), Rotation);
}
