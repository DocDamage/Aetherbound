"""Stable room variants for repeated Elderboom building uses."""

from hashlib import sha256


VARIANTS = {
    "Residence": {
        "Furniture/SM_Dresser_A": "Furniture/SM_Secretaire",
        "Furniture/SM_Table_B_Hex": "Furniture/SM_Table_B_Cut",
        "Furniture/SM_Chair_D": "Furniture/SM_stool_A",
    },
    "Workshop": {
        "Furniture/SM_Table_A": "Furniture/SM_Table_E",
        "Furniture/SM_stool_A": "Furniture/SM_Chair_D",
        "Boxes/SM_Box_Wooden_A": "Details/SM_Basket_Large_A",
    },
    "Storehouse": {
        "Barrels/SM_Barrel_A": "Barrels/SM_Barrel_B",
        "Details/SM_Basket_Large_A": "Details/SM_Bag_A",
    },
    "Hall": {
        "Furniture/SM_Table_F": "Furniture/SM_Table_B_Hex",
        "Furniture/SM_Dresser_A": "Furniture/SM_Secretaire",
    },
}


def room_layout(family, building_id):
    alternate = family in VARIANTS and sha256(building_id.encode("utf-8")).digest()[0] % 2
    return f"{family}Alternate" if alternate else family
