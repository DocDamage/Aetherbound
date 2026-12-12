#include "JRPGUIViewData.h"

#define LOCTEXT_NAMESPACE "JRPGUI"

bool UJRPGUIViewData::IsFiveMemberParty(const TArray<FJRPGPartyMemberView>& Party)
{
    if (Party.Num() != 5)
    {
        return false;
    }
    TSet<FName> Ids;
    for (const FJRPGPartyMemberView& Member : Party)
    {
        if (Member.CharacterId.IsNone() || Ids.Contains(Member.CharacterId))
        {
            return false;
        }
        Ids.Add(Member.CharacterId);
    }
    return true;
}

float UJRPGUIViewData::SafeFraction(int32 Current, int32 Maximum)
{
    if (Maximum <= 0)
    {
        return 0.0f;
    }
    return FMath::Clamp(static_cast<float>(Current) / static_cast<float>(Maximum), 0.0f, 1.0f);
}

EJRPGSaveAvailability UJRPGUIViewData::EvaluateManualSave(const FJRPGSaveContext& C)
{
    if (C.bInCombat)
    {
        return EJRPGSaveAvailability::InCombat;
    }
    if (C.bTransitioning)
    {
        return EJRPGSaveAvailability::Transitioning;
    }
    if (C.bAtDesignatedSavePoint)
    {
        return EJRPGSaveAvailability::Allowed;
    }
    switch (C.Location)
    {
    case EJRPGLocationKind::WildernessOrOverworld:
    case EJRPGLocationKind::OtherUnrestricted:
        return EJRPGSaveAvailability::Allowed;
    case EJRPGLocationKind::Town:
    case EJRPGLocationKind::Castle:
    case EJRPGLocationKind::Dungeon:
        return EJRPGSaveAvailability::NeedSavePoint;
    default:
        return EJRPGSaveAvailability::UnknownLocation;
    }
}

FText UJRPGUIViewData::SaveAvailabilityText(EJRPGSaveAvailability Availability)
{
    switch (Availability)
    {
    case EJRPGSaveAvailability::Allowed:
        return LOCTEXT("SaveAllowed", "Saving is available.");
    case EJRPGSaveAvailability::InCombat:
        return LOCTEXT("SaveCombat", "You cannot save during battle.");
    case EJRPGSaveAvailability::Transitioning:
        return LOCTEXT("SaveTransition", "Wait until the current transition ends.");
    case EJRPGSaveAvailability::NeedSavePoint:
        return LOCTEXT("SavePoint", "Use a designated save point in this area.");
    default:
        return LOCTEXT("SaveUnknown", "Saving is unavailable in the current location.");
    }
}

#undef LOCTEXT_NAMESPACE
