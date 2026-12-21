"""
Tamil Nadu Districts & Industrial Clusters Mapping for Water-Intel.

Provides structured, evidence-backed mappings of all 38 Tamil Nadu districts,
including district headquarters, SIPCOT industrial parks, SIDCO industrial estates,
major packaging/machinery clusters, and surrounding manufacturing corridors.

Prioritizes B2B, packaging machinery, water treatment, bottling, and industrial fabrication hubs.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Locality:
    name: str
    district: str
    priority: int  # 1: Major Hub / HQ, 2: Key SIPCOT/SIDCO Estate, 3: Manufacturing Cluster, 4: Town
    cluster_type: str  # 'district_hq', 'sipcot_park', 'sidco_estate', 'industrial_cluster', 'town'
    description: str = ""


@dataclass
class DistrictInfo:
    name: str
    localities: List[Locality] = field(default_factory=list)


# All 38 Official Districts of Tamil Nadu mapped to manufacturing & packaging localities
TAMIL_NADU_DISTRICTS: Dict[str, DistrictInfo] = {
    "Ariyalur": DistrictInfo(
        name="Ariyalur",
        localities=[
            Locality(name="Ariyalur", district="Ariyalur", priority=1, cluster_type="district_hq"),
            Locality(name="Sendurai", district="Ariyalur", priority=3, cluster_type="industrial_cluster", description="Mining & materials belt"),
            Locality(name="Jayankondam", district="Ariyalur", priority=3, cluster_type="town", description="Lignite & agro belt"),
        ],
    ),
    "Chengalpattu": DistrictInfo(
        name="Chengalpattu",
        localities=[
            Locality(name="Chengalpattu", district="Chengalpattu", priority=1, cluster_type="district_hq"),
            Locality(name="Maraimalai Nagar", district="Chengalpattu", priority=2, cluster_type="sipcot_park", description="Major SIPCOT automotive & machinery hub"),
            Locality(name="Mahindra World City", district="Chengalpattu", priority=2, cluster_type="industrial_cluster", description="Special economic & industrial zone"),
        ],
    ),
    "Chennai": DistrictInfo(
        name="Chennai",
        localities=[
            Locality(name="Chennai", district="Chennai", priority=1, cluster_type="district_hq"),
            Locality(name="Ambattur", district="Chennai", priority=2, cluster_type="sidco_estate", description="Largest MSME industrial estate in South Asia"),
            Locality(name="Guindy", district="Chennai", priority=2, cluster_type="sidco_estate", description="Guindy Industrial Estate"),
            Locality(name="Manali", district="Chennai", priority=3, cluster_type="industrial_cluster", description="Petrochemical & industrial cluster"),
        ],
    ),
    "Coimbatore": DistrictInfo(
        name="Coimbatore",
        localities=[
            Locality(name="Coimbatore", district="Coimbatore", priority=1, cluster_type="district_hq"),
            Locality(name="Kurichi", district="Coimbatore", priority=2, cluster_type="sidco_estate", description="Kurichi SIDCO Industrial Estate"),
            Locality(name="Peelamedu", district="Coimbatore", priority=2, cluster_type="industrial_cluster", description="Pump, motor & machinery hub"),
            Locality(name="Ganapathy", district="Coimbatore", priority=3, cluster_type="industrial_cluster", description="Engineering & tooling cluster"),
        ],
    ),
    "Cuddalore": DistrictInfo(
        name="Cuddalore",
        localities=[
            Locality(name="Cuddalore", district="Cuddalore", priority=1, cluster_type="district_hq"),
            Locality(name="SIPCOT Cuddalore", district="Cuddalore", priority=2, cluster_type="sipcot_park", description="Chemical & processing industrial complex"),
            Locality(name="Panruti", district="Cuddalore", priority=3, cluster_type="town", description="Agro-industrial processing cluster"),
        ],
    ),
    "Dharmapuri": DistrictInfo(
        name="Dharmapuri",
        localities=[
            Locality(name="Dharmapuri", district="Dharmapuri", priority=1, cluster_type="district_hq"),
            Locality(name="Palacode", district="Dharmapuri", priority=3, cluster_type="industrial_cluster", description="Food processing & bottling area"),
            Locality(name="Harur", district="Dharmapuri", priority=3, cluster_type="town"),
        ],
    ),
    "Dindigul": DistrictInfo(
        name="Dindigul",
        localities=[
            Locality(name="Dindigul", district="Dindigul", priority=1, cluster_type="district_hq"),
            Locality(name="Batlagundu", district="Dindigul", priority=3, cluster_type="industrial_cluster", description="Commercial & processing hub"),
            Locality(name="Palani", district="Dindigul", priority=3, cluster_type="town"),
        ],
    ),
    "Erode": DistrictInfo(
        name="Erode",
        localities=[
            Locality(name="Erode", district="Erode", priority=1, cluster_type="district_hq"),
            Locality(name="Perundurai", district="Erode", priority=2, cluster_type="sipcot_park", description="SIPCOT Industrial Growth Estate"),
            Locality(name="Bhavani", district="Erode", priority=3, cluster_type="industrial_cluster", description="Packaging & fabrication cluster"),
        ],
    ),
    "Kallakurichi": DistrictInfo(
        name="Kallakurichi",
        localities=[
            Locality(name="Kallakurichi", district="Kallakurichi", priority=1, cluster_type="district_hq"),
            Locality(name="Ulundurpet", district="Kallakurichi", priority=3, cluster_type="town", description="Transit & agro-industrial corridor"),
        ],
    ),
    "Kancheepuram": DistrictInfo(
        name="Kancheepuram",
        localities=[
            Locality(name="Kancheepuram", district="Kancheepuram", priority=1, cluster_type="district_hq"),
            Locality(name="Sriperumbudur", district="Kancheepuram", priority=2, cluster_type="sipcot_park", description="Major manufacturing & electronics corridor"),
            Locality(name="Oragadam", district="Kancheepuram", priority=2, cluster_type="sipcot_park", description="Heavy industrial & machinery growth centre"),
            Locality(name="Irungattukottai", district="Kancheepuram", priority=2, cluster_type="sipcot_park", description="SIPCOT Industrial Park"),
        ],
    ),
    "Karur": DistrictInfo(
        name="Karur",
        localities=[
            Locality(name="Karur", district="Karur", priority=1, cluster_type="district_hq"),
            Locality(name="Pugalur", district="Karur", priority=3, cluster_type="industrial_cluster", description="Paper, packaging & agro-chemical units"),
        ],
    ),
    "Krishnagiri": DistrictInfo(
        name="Krishnagiri",
        localities=[
            Locality(name="Krishnagiri", district="Krishnagiri", priority=1, cluster_type="district_hq"),
            Locality(name="Hosur", district="Krishnagiri", priority=1, cluster_type="sipcot_park", description="Major industrial machinery & manufacturing hub"),
            Locality(name="Bargur", district="Krishnagiri", priority=2, cluster_type="sipcot_park", description="SIPCOT Industrial Park Bargur"),
        ],
    ),
    "Madurai": DistrictInfo(
        name="Madurai",
        localities=[
            Locality(name="Madurai", district="Madurai", priority=1, cluster_type="district_hq"),
            Locality(name="Kappalur", district="Madurai", priority=2, cluster_type="sidco_estate", description="Kappalur SIDCO Industrial Estate"),
            Locality(name="Uranganpatti", district="Madurai", priority=3, cluster_type="sidco_estate", description="SIDCO Industrial Estate"),
        ],
    ),
    "Mayiladuthurai": DistrictInfo(
        name="Mayiladuthurai",
        localities=[
            Locality(name="Mayiladuthurai", district="Mayiladuthurai", priority=1, cluster_type="district_hq"),
            Locality(name="Sirkazhi", district="Mayiladuthurai", priority=3, cluster_type="town"),
        ],
    ),
    "Nagapattinam": DistrictInfo(
        name="Nagapattinam",
        localities=[
            Locality(name="Nagapattinam", district="Nagapattinam", priority=1, cluster_type="district_hq"),
            Locality(name="Vedaranyam", district="Nagapattinam", priority=3, cluster_type="industrial_cluster", description="Salt, chemical & packaging belt"),
        ],
    ),
    "Kanniyakumari": DistrictInfo(
        name="Kanniyakumari",
        localities=[
            Locality(name="Nagercoil", district="Kanniyakumari", priority=1, cluster_type="district_hq"),
            Locality(name="Marthandam", district="Kanniyakumari", priority=3, cluster_type="town"),
        ],
    ),
    "Namakkal": DistrictInfo(
        name="Namakkal",
        localities=[
            Locality(name="Namakkal", district="Namakkal", priority=1, cluster_type="district_hq"),
            Locality(name="Tiruchengode", district="Namakkal", priority=2, cluster_type="industrial_cluster", description="Major machinery & rig fabrication cluster"),
            Locality(name="Rasipuram", district="Namakkal", priority=3, cluster_type="town"),
        ],
    ),
    "Perambalur": DistrictInfo(
        name="Perambalur",
        localities=[
            Locality(name="Perambalur", district="Perambalur", priority=1, cluster_type="district_hq"),
            Locality(name="Elambalur", district="Perambalur", priority=2, cluster_type="sipcot_park", description="SIPCOT Industrial Park Perambalur"),
        ],
    ),
    "Pudukkottai": DistrictInfo(
        name="Pudukkottai",
        localities=[
            Locality(name="Pudukkottai", district="Pudukkottai", priority=1, cluster_type="district_hq"),
            Locality(name="SIPCOT Pudukkottai", district="Pudukkottai", priority=2, cluster_type="sipcot_park", description="Machitha SIPCOT Industrial Complex"),
        ],
    ),
    "Ramanathapuram": DistrictInfo(
        name="Ramanathapuram",
        localities=[
            Locality(name="Ramanathapuram", district="Ramanathapuram", priority=1, cluster_type="district_hq"),
            Locality(name="Paramakudi", district="Ramanathapuram", priority=3, cluster_type="town"),
        ],
    ),
    "Ranipet": DistrictInfo(
        name="Ranipet",
        localities=[
            Locality(name="Ranipet", district="Ranipet", priority=1, cluster_type="district_hq"),
            Locality(name="SIPCOT Ranipet", district="Ranipet", priority=2, cluster_type="sipcot_park", description="Heavy engineering, boiler & machinery ancillaries"),
            Locality(name="Arakkonam", district="Ranipet", priority=3, cluster_type="town", description="Railway & heavy fabrication cluster"),
        ],
    ),
    "Salem": DistrictInfo(
        name="Salem",
        localities=[
            Locality(name="Salem", district="Salem", priority=1, cluster_type="district_hq"),
            Locality(name="Mettur", district="Salem", priority=2, cluster_type="industrial_cluster", description="Chemical, water treatment & metals cluster"),
            Locality(name="Omalur", district="Salem", priority=3, cluster_type="town"),
        ],
    ),
    "Sivaganga": DistrictInfo(
        name="Sivaganga",
        localities=[
            Locality(name="Sivaganga", district="Sivaganga", priority=1, cluster_type="district_hq"),
            Locality(name="Karaikudi", district="Sivaganga", priority=2, cluster_type="industrial_cluster", description="Chemical & research/engineering institutions"),
            Locality(name="Manamadurai", district="Sivaganga", priority=2, cluster_type="sipcot_park", description="SIPCOT Manamadurai Industrial Complex"),
        ],
    ),
    "Tenkasi": DistrictInfo(
        name="Tenkasi",
        localities=[
            Locality(name="Tenkasi", district="Tenkasi", priority=1, cluster_type="district_hq"),
            Locality(name="Sankarankovil", district="Tenkasi", priority=3, cluster_type="town"),
        ],
    ),
    "Thanjavur": DistrictInfo(
        name="Thanjavur",
        localities=[
            Locality(name="Thanjavur", district="Thanjavur", priority=1, cluster_type="district_hq"),
            Locality(name="Kumbakonam", district="Thanjavur", priority=2, cluster_type="town", description="Commercial & brassware fabrication center"),
        ],
    ),
    "Theni": DistrictInfo(
        name="Theni",
        localities=[
            Locality(name="Theni", district="Theni", priority=1, cluster_type="district_hq"),
            Locality(name="Bodinayakanur", district="Theni", priority=3, cluster_type="town", description="Agro-industrial packaging corridor"),
        ],
    ),
    "Thoothukudi": DistrictInfo(
        name="Thoothukudi",
        localities=[
            Locality(name="Thoothukudi", district="Thoothukudi", priority=1, cluster_type="district_hq"),
            Locality(name="SIPCOT Thoothukudi", district="Thoothukudi", priority=2, cluster_type="sipcot_park", description="Major port, petrochemical & heavy chemical park"),
            Locality(name="Kovilpatti", district="Thoothukudi", priority=3, cluster_type="industrial_cluster", description="Food packaging & match machinery cluster"),
        ],
    ),
    "Tiruchirappalli": DistrictInfo(
        name="Tiruchirappalli",
        localities=[
            Locality(name="Tiruchirappalli", district="Tiruchirappalli", priority=1, cluster_type="district_hq"),
            Locality(name="Trichy", district="Tiruchirappalli", priority=1, cluster_type="district_hq", description="Common shorthand / industrial search name"),
            Locality(name="Thuvakudi", district="Tiruchirappalli", priority=2, cluster_type="sidco_estate", description="Fabrication & BHEL heavy engineering ancillaries"),
            Locality(name="Manapparai", district="Tiruchirappalli", priority=2, cluster_type="sipcot_park", description="SIPCOT Industrial Park Manapparai"),
        ],
    ),
    "Tirunelveli": DistrictInfo(
        name="Tirunelveli",
        localities=[
            Locality(name="Tirunelveli", district="Tirunelveli", priority=1, cluster_type="district_hq"),
            Locality(name="Gangaikondan", district="Tirunelveli", priority=2, cluster_type="sipcot_park", description="SIPCOT Industrial Park & IT SEZ"),
        ],
    ),
    "Tirupathur": DistrictInfo(
        name="Tirupathur",
        localities=[
            Locality(name="Tirupathur", district="Tirupathur", priority=1, cluster_type="district_hq"),
            Locality(name="Vaniyambadi", district="Tirupathur", priority=3, cluster_type="industrial_cluster", description="Leather, packaging & processing units"),
            Locality(name="Ambur", district="Tirupathur", priority=3, cluster_type="industrial_cluster", description="Export packaging & footwear machinery corridor"),
        ],
    ),
    "Tiruppur": DistrictInfo(
        name="Tiruppur",
        localities=[
            Locality(name="Tiruppur", district="Tiruppur", priority=1, cluster_type="district_hq"),
            Locality(name="Palladam", district="Tiruppur", priority=2, cluster_type="industrial_cluster", description="Industrial growth corridor"),
            Locality(name="Avinashi", district="Tiruppur", priority=3, cluster_type="town"),
        ],
    ),
    "Tiruvallur": DistrictInfo(
        name="Tiruvallur",
        localities=[
            Locality(name="Tiruvallur", district="Tiruvallur", priority=1, cluster_type="district_hq"),
            Locality(name="Gummidipoondi", district="Tiruvallur", priority=2, cluster_type="sipcot_park", description="Major SIPCOT plastics, packaging & machinery hub"),
            Locality(name="Thirumazhisai", district="Tiruvallur", priority=2, cluster_type="sidco_estate", description="SIDCO Industrial Estate"),
        ],
    ),
    "Tiruvarur": DistrictInfo(
        name="Tiruvarur",
        localities=[
            Locality(name="Tiruvarur", district="Tiruvarur", priority=1, cluster_type="district_hq"),
            Locality(name="Mannargudi", district="Tiruvarur", priority=3, cluster_type="town"),
        ],
    ),
    "Tiruvannamalai": DistrictInfo(
        name="Tiruvannamalai",
        localities=[
            Locality(name="Tiruvannamalai", district="Tiruvannamalai", priority=1, cluster_type="district_hq"),
            Locality(name="Cheyyar", district="Tiruvannamalai", priority=2, cluster_type="sipcot_park", description="Major SIPCOT manufacturing & electronics hub"),
            Locality(name="Arani", district="Tiruvannamalai", priority=3, cluster_type="town"),
        ],
    ),
    "The Nilgiris": DistrictInfo(
        name="The Nilgiris",
        localities=[
            Locality(name="Ooty", district="The Nilgiris", priority=1, cluster_type="district_hq"),
            Locality(name="Coonoor", district="The Nilgiris", priority=3, cluster_type="town"),
        ],
    ),
    "Vellore": DistrictInfo(
        name="Vellore",
        localities=[
            Locality(name="Vellore", district="Vellore", priority=1, cluster_type="district_hq"),
            Locality(name="Katpadi", district="Vellore", priority=2, cluster_type="industrial_cluster", description="Rail & industrial transit corridor"),
            Locality(name="Gudiyatham", district="Vellore", priority=3, cluster_type="town"),
        ],
    ),
    "Viluppuram": DistrictInfo(
        name="Viluppuram",
        localities=[
            Locality(name="Viluppuram", district="Viluppuram", priority=1, cluster_type="district_hq"),
            Locality(name="Tindivanam", district="Viluppuram", priority=2, cluster_type="sipcot_park", description="SIPCOT Industrial Park Tindivanam"),
        ],
    ),
    "Virudhunagar": DistrictInfo(
        name="Virudhunagar",
        localities=[
            Locality(name="Virudhunagar", district="Virudhunagar", priority=1, cluster_type="district_hq"),
            Locality(name="Sivakasi", district="Virudhunagar", priority=1, cluster_type="industrial_cluster", description="Global printing, corrugated packaging & machinery capital"),
            Locality(name="Rajapalayam", district="Virudhunagar", priority=3, cluster_type="industrial_cluster", description="Textile & surgical machinery cluster"),
        ],
    ),
}


def get_all_districts() -> List[str]:
    """Returns sorted list of all 38 district names."""
    return sorted(list(TAMIL_NADU_DISTRICTS.keys()))


def get_localities_for_district(district_name: str, max_priority: int = 3) -> List[Locality]:
    """
    Returns localities for a given district filtered up to max_priority (inclusive).
    """
    d_info = TAMIL_NADU_DISTRICTS.get(district_name)
    if not d_info:
        return []
    return [loc for loc in d_info.localities if loc.priority <= max_priority]


def get_all_localities(max_priority: int = 3) -> List[Locality]:
    """
    Returns all localities across all 38 districts filtered up to max_priority.
    """
    localities: List[Locality] = []
    for d_name in get_all_districts():
        localities.extend(get_localities_for_district(d_name, max_priority=max_priority))
    return localities
