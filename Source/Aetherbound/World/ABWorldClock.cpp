#include "ABWorldClock.h"

namespace
{
constexpr double HoursPerDay = 24.0;
constexpr double DawnHour = 6.0;
}

void UABWorldClock::SetAbsoluteHours(double Hours)
{
    if (FMath::IsFinite(Hours) && Hours >= 0.0 && Hours < MAX_int32 * HoursPerDay)
    {
        AbsoluteHours = Hours;
    }
}

void UABWorldClock::RestoreOnce(double SavedHours)
{
    if (!bRestored)
    {
        SetAbsoluteHours(SavedHours);
        bRestored = true;
    }
}

void UABWorldClock::RestUntilDawn()
{
    const int32 DawnDay = GetDay() + (GetHour() >= DawnHour ? 1 : 0);
    SetAbsoluteHours(DawnDay * HoursPerDay + DawnHour);
}

void UABWorldClock::Advance(float DeltaSeconds)
{
    AbsoluteHours += DeltaSeconds * HoursPerDay / (60.0 * FMath::Max(1.0, DayLengthMinutes));
}

double UABWorldClock::GetHour() const
{
    return FMath::Fmod(AbsoluteHours, HoursPerDay);
}

int32 UABWorldClock::GetDay() const
{
    return FMath::FloorToInt32(AbsoluteHours / HoursPerDay);
}

void UABWorldClock::SetHour(double Hour)
{
    if (FMath::IsFinite(Hour))
    {
        const double Wrapped = FMath::Fmod(Hour, HoursPerDay);
        AbsoluteHours = GetDay() * HoursPerDay + (Wrapped < 0.0 ? Wrapped + HoursPerDay : Wrapped);
    }
}
