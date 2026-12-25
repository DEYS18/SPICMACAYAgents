"""
The state of an Indian city, from a built-in list of the cities chapters name most often. A city that exists in more than one
state ("Aurangabad") gives all of them, so the caller asks instead of guessing. Anything not listed is left to a web lookup.
"""
import re
from typing import List

from app.core.text_utils import CITY_ALIASES, normalize

_STATE_CITIES = {
    'Maharashtra': ('Mumbai, Pune, Nagpur, Nashik, Thane, Aurangabad, Chhatrapati Sambhajinagar, Kolhapur, Solapur, Amravati, '
        'Navi Mumbai, Sangli, Satara, Jalgaon, Akola, Latur, Nanded, Ahmednagar, Ratnagiri, Panvel, Kalyan, '
        'Wardha'),
    'Delhi': 'Delhi, New Delhi',
    'Karnataka': ('Bengaluru, Mysuru, Mangaluru, Hubballi, Belagavi, Dharwad, Kalaburagi, Ballari, Shivamogga, Udupi, '
        'Davanagere, Tumakuru, Manipal, Hassan, Bidar, Vijayapura'),
    'Tamil Nadu': ('Chennai, Coimbatore, Madurai, Tiruchirappalli, Salem, Tirunelveli, Thanjavur, Vellore, Erode, Tiruppur, '
        'Kanchipuram, Kumbakonam, Hosur, Nagercoil, Thoothukudi'),
    'Telangana': 'Hyderabad, Secunderabad, Warangal, Karimnagar, Nizamabad, Khammam',
    'Andhra Pradesh': ('Visakhapatnam, Vijayawada, Tirupati, Guntur, Nellore, Kurnool, Rajahmundry, Kakinada, Anantapur, Kadapa, '
        'Amaravati, Puttaparthi'),
    'West Bengal': 'Kolkata, Howrah, Siliguri, Durgapur, Asansol, Kharagpur, Santiniketan, Bardhaman, Darjeeling, Kalyani',
    'Gujarat': 'Ahmedabad, Surat, Vadodara, Rajkot, Gandhinagar, Bhavnagar, Jamnagar, Junagadh, Anand, Bhuj, Mehsana',
    'Rajasthan': 'Jaipur, Jodhpur, Udaipur, Kota, Ajmer, Bikaner, Pilani, Alwar, Bhilwara, Sikar, Jaisalmer, Mount Abu',
    'Uttar Pradesh': ('Lucknow, Kanpur, Varanasi, Prayagraj, Agra, Meerut, Noida, Greater Noida, Ghaziabad, Gorakhpur, Mathura, '
        'Aligarh, Bareilly, Moradabad, Jhansi, Ayodhya, Saharanpur, Firozabad'),
    'Bihar': 'Patna, Gaya, Bhagalpur, Muzaffarpur, Darbhanga, Purnia, Bodh Gaya, Nalanda, Arrah',
    'Madhya Pradesh': 'Bhopal, Indore, Gwalior, Jabalpur, Ujjain, Sagar, Rewa, Satna, Khajuraho',
    'Chandigarh': 'Chandigarh',
    'Punjab': 'Ludhiana, Amritsar, Jalandhar, Patiala, Mohali, Bathinda, Pathankot',
    'Haryana': 'Gurugram, Faridabad, Panipat, Ambala, Rohtak, Hisar, Karnal, Sonipat, Kurukshetra, Panchkula',
    'Uttarakhand': 'Dehradun, Haridwar, Roorkee, Nainital, Haldwani, Rishikesh, Mussoorie, Pantnagar',
    'Himachal Pradesh': 'Shimla, Dharamshala, Solan, Mandi, Kullu, Manali, Palampur',
    'Jammu and Kashmir': 'Srinagar, Jammu',
    'Assam': 'Guwahati, Dibrugarh, Silchar, Jorhat, Tezpur, Nagaon',
    'Odisha': 'Bhubaneswar, Cuttack, Puri, Rourkela, Sambalpur, Berhampur, Konark',
    'Jharkhand': 'Ranchi, Jamshedpur, Dhanbad, Bokaro, Hazaribagh, Deoghar',
    'Chhattisgarh': 'Raipur, Bilaspur, Bhilai, Durg, Korba, Raigarh',
    'Kerala': ('Thiruvananthapuram, Kochi, Kozhikode, Thrissur, Kannur, Kollam, Palakkad, Alappuzha, Kottayam, '
        'Malappuram, Kalady'),
    'Goa': 'Panaji, Margao, Vasco da Gama, Mapusa, Ponda',
    'Manipur': 'Imphal',
    'Meghalaya': 'Shillong',
    'Tripura': 'Agartala',
    'Sikkim': 'Gangtok',
    'Mizoram': 'Aizawl',
    'Nagaland': 'Kohima, Dimapur',
    'Arunachal Pradesh': 'Itanagar',
    'Puducherry': 'Puducherry, Auroville',
}
_ALSO_IN = {'aurangabad': ['Maharashtra', 'Bihar'], 'bilaspur': ['Chhattisgarh', 'Himachal Pradesh'],
            'hamirpur': ['Himachal Pradesh', 'Uttar Pradesh'], 'udaipur': ['Rajasthan', 'Tripura'],
            'pratapgarh': ['Rajasthan', 'Uttar Pradesh'], 'fatehpur': ['Uttar Pradesh', 'Rajasthan']}


def _key(name) -> str:
    n = re.sub(r'\b(city|district|dist)\b', '', normalize(name or ''))
    return ' '.join(CITY_ALIASES.get(w, w) for w in n.split())


def _build():
    table = {}
    for state, cities in _STATE_CITIES.items():
        for c in cities.split(','):
            table.setdefault(_key(c), []).append(state)
    table.update(_ALSO_IN)
    return table


_TABLE = _build()


def states_of_city(city) -> List[str]:
    """The state(s) of a city, [] when it is not on the list. More than one means the name is shared."""
    return list(_TABLE.get(_key(city), [])) if _key(city) else []


def state_matches_city(city, state) -> bool:
    known = states_of_city(city)
    s = normalize(state or '').replace(' and ', ' ')
    return not known or any(k == s or k.startswith(s) or s.startswith(k) for k in (normalize(x).replace(' and ', ' ') for x in known))


def fill_state(city, state):
    """(state, note): the state filled in from the city when it is certain, and a note to pass on when it was filled or disagrees."""
    city, state = (city or '').strip(), (state or '').strip()
    known = states_of_city(city)
    if city and not state and len(known) == 1:
        return known[0], f'The state ({known[0]}) was filled in from the city: mention it in one line so they can correct it.'
    if city and state and not state_matches_city(city, state):
        return state, f"{city} is usually in {' or '.join(known)}, not {state}: check the state with the coordinator."
    return state, None
