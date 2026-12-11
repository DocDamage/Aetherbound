#pragma once

#include "ABPartyGear.h"

class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

struct FABWeaponVisual
{
    UStaticMesh* Mesh = nullptr;
    float Length = 0.0f;
    EABGearGrip Grip = EABGearGrip::Standard;
};

namespace ABGearAppearance
{
FABWeaponVisual Primary(FName Warrior, FName Equipped);
FABWeaponVisual Secondary(FName Warrior, FName Equipped);
void Stow(USkeletalMeshComponent& Wearer, TObjectPtr<UStaticMeshComponent>& Component, FName Name,
    FName Warrior, const FABWeaponVisual& Weapon, bool bOffHand, bool bPaired);
void HoldOffHand(UStaticMeshComponent& Component, FVector Wrist, FVector Forward, bool bShield);
}
