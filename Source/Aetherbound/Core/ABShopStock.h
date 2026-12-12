#pragma once

#include "CoreMinimal.h"

class AABPartyShop;
struct FABGearItem;

TArray<const FABGearItem*> GetPartyShopStock(const AABPartyShop& Shop, FName Warrior);
