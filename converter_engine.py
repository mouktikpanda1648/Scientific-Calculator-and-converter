import math
import time
import threading
import json
import urllib.request
import urllib.error
class ConverterEngine:
    def __init__(self):
        # ---------------------------------------------------------
        # MULTIPLIER-BASED CONVERSIONS (Stored relative to a Base Unit)
        # ---------------------------------------------------------
        self.rates = {
            "Length": {
                "base": "Meter",
                "units": {
                    "Meter": 1.0,
                    "Kilometer": 1000.0,
                    "Hectometer": 100.0,
                    "Decameter": 10.0,
                    "Decimeter": 0.1,
                    "Centimeter": 0.01,
                    "Millimeter": 0.001,
                    "Micrometer": 1e-6,
                    "Nanometer": 1e-9,
                    "Picometer": 1e-12,
                    "Mile": 1609.344,
                    "Yard": 0.9144,
                    "Foot": 0.3048,
                    "Inch": 0.0254,
                    "Nautical Mile": 1852.0,
                    "Furlong": 201.168,
                    "Chain": 20.1168,
                    "Rod / Pole": 5.0292,
                    "League (Land)": 4828.032,
                    "Cubit": 0.4572,
                    "Fathom": 1.8288,
                    "Light Year": 9.4607304725808e15,
                    "Astronomical Unit": 1.49597870700e11,
                    "Parsec": 3.08567758e16,
                    "Gaj (Indian Yard)": 0.9144
                }
            },
            "Mass": {
                "base": "Kilogram",
                "units": {
                    "Kilogram": 1.0,
                    "Gram": 0.001,
                    "Milligram": 1e-6,
                    "Microgram": 1e-9,
                    "Metric Tonne": 1000.0,
                    "Quintal (Indian)": 100.0,
                    "Pound": 0.45359237,
                    "Ounce": 0.028349523125,
                    "Stone": 6.35029318,
                    "Grain": 0.00006479891,
                    "Dram (Avoirdupois)": 0.0017718451953125,
                    "Slug": 14.59390294,
                    "US Ton (Short)": 907.18474,
                    "Imperial Ton (Long)": 1016.04691,
                    "Hundredweight (US Short, 100lb)": 45.359237,
                    "Hundredweight (UK Long, 112lb)": 50.80234544,
                    "Carat": 0.0002,
                    "Tola (Indian Gold)": 0.0116638038,
                    "Maund (Indian)": 37.3242,
                    "Seer (Indian)": 0.93310
                }
            },
            "Volume": {
                "base": "Liter",
                "units": {
                    "Liter": 1.0,
                    "Milliliter": 0.001,
                    "Centiliter": 0.01,
                    "Deciliter": 0.1,
                    "Hectoliter": 100.0,
                    "Cubic Meter": 1000.0,
                    "Cubic Centimeter": 0.001,
                    "Cubic Millimeter": 1e-6,
                    "Cubic Inch": 0.01638706,
                    "Cubic Foot": 28.3168466,
                    "Cubic Yard": 764.554858,
                    "US Gallon": 3.78541178,
                    "US Quart": 0.946352946,
                    "US Pint": 0.473176473,
                    "US Cup": 0.236588236,
                    "US Fluid Ounce": 0.02957353,
                    "US Tablespoon": 0.01478676,
                    "US Teaspoon": 0.00492892,
                    "US Minim": 0.00006161152,
                    "Imperial Gallon": 4.54609,
                    "Imperial Quart": 1.1365225,
                    "Imperial Pint": 0.56826125,
                    "Imperial Fluid Ounce": 0.02841306,
                    "Imperial Cup": 0.284131,
                    "Imperial Tablespoon": 0.0177582,
                    "Imperial Teaspoon": 0.00591939,
                    "UK Beer Barrel": 163.65924,
                    "Oil Barrel": 158.987295
                }
            },
            "Area": {
                "base": "Square Meter",
                "units": {
                    "Square Meter": 1.0,
                    "Square Kilometer": 1e6,
                    "Hectare": 10000.0,
                    "Are": 100.0,
                    "Square Centimeter": 0.0001,
                    "Square Millimeter": 1e-6,
                    "Square Mile": 2589988.11,
                    "Acre": 4046.85642,
                    "Rood": 1011.7141056,
                    "Square Yard": 0.83612736,
                    "Square Foot": 0.09290304,
                    "Square Inch": 0.00064516,
                    "US Survey Section (1 sq mi)": 2589988.11,
                    "US Survey Township (36 sq mi)": 93239581.96,
                    "Bigha (Standard)": 2529.285,
                    "Katha (Indian)": 126.464,
                    "Decimal (Indian Land)": 40.468564,
                    "Guntha (Indian)": 101.1714,
                    "Square Gaj (Indian)": 0.83612736
                }
            },
            "Speed": {
                "base": "Meters per second",
                "units": {
                    "Meters per second": 1.0,
                    "Kilometers per hour": 0.277777778,
                    "Miles per hour": 0.44704,
                    "Feet per second": 0.3048,
                    "Knot": 0.514444444,
                    "Mach (Standard)": 340.3,
                    "Speed of Light (c)": 299792458.0
                }
            },
            "Time": {
                "base": "Second",
                "units": {
                    "Second": 1.0,
                    "Millisecond": 0.001,
                    "Microsecond": 1e-6,
                    "Nanosecond": 1e-9,
                    "Picosecond": 1e-12,
                    "Minute": 60.0,
                    "Hour": 3600.0,
                    "Day": 86400.0,
                    "Week": 604800.0,
                    "Fortnight": 1209600.0,
                    "Month (30.44 days)": 2629746.0,
                    "Year (365.24 days)": 31556952.0,
                    "Decade": 315569520.0,
                    "Century": 3155695200.0,
                    "Millennium": 31556952000.0
                }
            },
            "Pressure": {
                "base": "Pascal",
                "units": {
                    "Pascal": 1.0,
                    "Hectopascal": 100.0,
                    "Kilopascal": 1000.0,
                    "Megapascal": 1e6,
                    "Bar": 100000.0,
                    "Millibar": 100.0,
                    "PSI": 6894.75729,
                    "ksi (Kilopound per sq inch)": 6894757.29,
                    "Standard Atmosphere (atm)": 101325.0,
                    "Technical Atmosphere (at)": 98066.5,
                    "Torr": 133.322368,
                    "Millimeter of Mercury (mmHg)": 133.322387,
                    "Inch of Mercury (inHg)": 3386.389
                }
            },
            "Energy": {
                "base": "Joule",
                "units": {
                    "Joule": 1.0,
                    "Kilojoule": 1000.0,
                    "Megajoule": 1e6,
                    "Gigajoule": 1e9,
                    "Erg": 1e-7,
                    "Calorie (Gram)": 4.184,
                    "Kilocalorie (Food)": 4184.0,
                    "Watt-hour": 3600.0,
                    "Kilowatt-hour": 3600000.0,
                    "Megawatt-hour": 3.6e9,
                    "Electron-volt (eV)": 1.602176634e-19,
                    "British Thermal Unit (BTU)": 1055.05585,
                    "US Therm": 105480400.0,
                    "Foot-pound": 1.35581795
                }
            },
            "Power": {
                "base": "Watt",
                "units": {
                    "Watt": 1.0,
                    "Milliwatt": 0.001,
                    "Kilowatt": 1000.0,
                    "Megawatt": 1e6,
                    "Gigawatt": 1e9,
                    "Horsepower (Mechanical)": 745.699872,
                    "Horsepower (Metric)": 735.49875,
                    "BTU per hour": 0.29307107017,
                    "Foot-pounds per minute": 0.0225969658,
                    "Ton of Refrigeration": 3516.8528
                }
            },
            "Force": {
                "base": "Newton",
                "units": {
                    "Newton": 1.0,
                    "Kilonewton": 1000.0,
                    "Meganewton": 1e6,
                    "Dyne": 1e-5,
                    "Pound-force (lbf)": 4.44822162,
                    "Kilogram-force (kgf)": 9.80665,
                    "Kip (Kilopound-force)": 4448.2216,
                    "Poundal": 0.138254954,
                    "Ounce-force": 0.27801385
                }
            },
            "Angle": {
                "base": "Degree",
                "units": {
                    "Degree": 1.0,
                    "Radian": 57.295779513082,
                    "Gradian": 0.9,
                    "Minute of Arc": 0.0166666667,
                    "Second of Arc": 0.000277777778,
                    "Milliradian": 0.0572957795,
                    "Point (Compass)": 11.25,
                    "Revolution (Turn)": 360.0
                }
            },
            "Data": {
                "base": "Byte",
                "units": {
                    "Bit": 0.125,
                    "Nibble": 0.5,
                    "Byte": 1.0,
                    "Kilobyte (KB)": 1e3,
                    "Megabyte (MB)": 1e6,
                    "Gigabyte (GB)": 1e9,
                    "Terabyte (TB)": 1e12,
                    "Petabyte (PB)": 1e15,
                    "Kibibyte (KiB)": 1024.0,
                    "Mebibyte (MiB)": 1048576.0,
                    "Gibibyte (GiB)": 1073741824.0,
                    "Tebibyte (TiB)": 1099511627776.0,
                    "Pebibyte (PiB)": 1125899906842624.0
                }
            },
            "Data Transfer Rate": {
                "base": "Bits per second (bps)",
                "units": {
                    "Bits per second (bps)": 1.0,
                    "Kilobits per second (Kbps)": 1000.0,
                    "Megabits per second (Mbps)": 1e6,
                    "Gigabits per second (Gbps)": 1e9,
                    "Terabits per second (Tbps)": 1e12,
                    "Bytes per second (B/s)": 8.0,
                    "Kilobytes per second (KB/s)": 8000.0,
                    "Megabytes per second (MB/s)": 8e6,
                    "Gigabytes per second (GB/s)": 8e9,
                    "Kibibits per second (Kibps)": 1024.0,
                    "Mebibits per second (Mibps)": 1048576.0
                }
            },
            "Frequency": {
                "base": "Hertz (Hz)",
                "units": {
                    "Hertz (Hz)": 1.0,
                    "Kilohertz (kHz)": 1000.0,
                    "Megahertz (MHz)": 1e6,
                    "Gigahertz (GHz)": 1e9,
                    "Terahertz (THz)": 1e12,
                    "RPM (Revolutions per minute)": 1.0 / 60.0
                }
            }
        }

        # ---------------------------------------------------------
        # SPECIAL CONVERSIONS (Non-Multiplier Based)
        # ---------------------------------------------------------
        self.special_categories = ["Temperature", "Numeral Systems", "Fuel"]

        self.temp_units = ["Celsius", "Fahrenheit", "Kelvin", "Rankine", "Réaumur"]
        self.numeral_units = ["Decimal (Base 10)", "Binary (Base 2)", "Hexadecimal (Base 16)", "Octal (Base 8)"]
        self.fuel_units = [
            "Kilometers per liter (km/L)",
            "Liters per 100 kilometers (L/100km)",
            "Miles per gallon (US)",
            "Miles per gallon (UK)"
        ]

        # ---------------------------------------------------------
        # CURRENCY (Live rates via Frankfurter.app — no API key needed)
        # ---------------------------------------------------------
        # Rates are always cached relative to 1 USD, e.g. {"USD": 1.0, "EUR": 0.92, ...}
        # --- NEW: API Status Tracker ---
        self.api_status = "Fetching..."
        
        # --- NEW: Launch the live API fetcher automatically in the background! ---
        self._currency_rates = None
        self._currency_names = None            # {"USD": "United States Dollar", ...}
        self._currency_fetched_at = 0.0
        self._currency_cache_seconds = 3600    # refresh at most once an hour
        self._currency_lock = threading.Lock()
        self._currency_names_lock = threading.Lock()

        # Used only if the live currency list can't be fetched yet (e.g. no
        # internet the very first time the Currency tab is opened), so the
        # category still shows something useful instead of being empty.
        self._currency_fallback_names = {
            "USD": "US Dollar", "EUR": "Euro", "GBP": "British Pound",
            "JPY": "Japanese Yen", "INR": "Indian Rupee", "AUD": "Australian Dollar",
            "CAD": "Canadian Dollar", "CHF": "Swiss Franc", "CNY": "Chinese Yuan",
            "HKD": "Hong Kong Dollar", "NZD": "New Zealand Dollar", "SEK": "Swedish Krona",
            "SGD": "Singapore Dollar", "NOK": "Norwegian Krone", "ZAR": "South African Rand",
            "AED": "UAE Dirham", "BRL": "Brazilian Real", "MXN": "Mexican Peso",
            "KRW": "South Korean Won", "IDR": "Indonesian Rupiah", "TRY": "Turkish Lira",
            "RUB": "Russian Ruble", "SAR": "Saudi Riyal", "THB": "Thai Baht",
            "PLN": "Polish Zloty", "DKK": "Danish Krone", "CZK": "Czech Koruna",
            "HUF": "Hungarian Forint", "ILS": "Israeli Shekel", "MYR": "Malaysian Ringgit",
            "PHP": "Philippine Peso"
        }

    def get_categories(self):
        """Returns a list of all available converter categories."""
        return list(self.rates.keys()) + self.special_categories + ["Currency"]

    def get_units(self, category):
        """Returns a list of available units for a given category."""
        if category == "Temperature":
            return self.temp_units
        elif category == "Numeral Systems":
            return self.numeral_units
        elif category == "Fuel":
            return self.fuel_units
        elif category == "Currency":
            return self.get_currency_units()
        elif category in self.rates:
            return list(self.rates[category]["units"].keys())
        return []

    # ---------------------------------------------------------
    # CURRENCY HELPERS
    # ---------------------------------------------------------
    def _http_get_json(self, url, timeout=5):
        """
        Minimal GET-and-parse-JSON helper using only the Python standard
        library (urllib) — no third-party packages required.
        Raises on any failure; callers catch broadly and fall back.
        """
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
        return json.loads(raw)

    def get_currency_units(self):
        """
        Returns a sorted "CODE - Full Name" string for every currency
        Frankfurter supports (170+, all ISO currencies it tracks). Falls
        back to a static list of major currencies if the live name list
        hasn't been fetched yet and can't be reached right now.
        """
        self._ensure_currency_names()
        names = self._currency_names or self._currency_fallback_names
        return [f"{code} - {name}" for code, name in sorted(names.items())]

    def prefetch_currency_data(self):
        """
        Warms the currency name/rate caches. Safe to call from a background
        thread so the UI can start this the moment the app opens, and the
        Currency tab feels instant by the time the user actually taps it.
        """
        self._ensure_currency_names()
        self._ensure_currency_rates()

    def _ensure_currency_names(self):
        """Fetches the {code: name} list once. Names essentially never
        change, so there's no TTL — just cache indefinitely and retry
        on a later call if the very first attempt failed offline."""
        if self._currency_names is not None:
            return
        with self._currency_names_lock:
            if self._currency_names is not None:
                return  # another thread already fetched it while we waited
            try:
                data = self._http_get_json("https://api.frankfurter.app/currencies")
                if isinstance(data, dict) and data:
                    self._currency_names = data
            except Exception:
                # Leave as None — get_currency_units() falls back to the
                # static list, and we'll simply try again next call.
                pass

    def _ensure_currency_rates(self):
        """
        Makes sure self._currency_rates holds data that's fresh enough
        (all rates expressed relative to 1 USD). Returns (ok, error_message).
        """
        with self._currency_lock:
            fresh_enough = (
                self._currency_rates is not None
                and (time.time() - self._currency_fetched_at) < self._currency_cache_seconds
            )
            if fresh_enough:
                return True, ""

            try:
                data = self._http_get_json("https://api.frankfurter.app/latest?from=USD")
                rates = dict(data.get("rates", {}))
                rates["USD"] = 1.0  # Frankfurter omits the base currency itself
                if len(rates) < 2:
                    raise ValueError("Empty rate table")
                self._currency_rates = rates
                self._currency_fetched_at = time.time()
                self.api_status = "Live"
                return True, ""
            except Exception:
                self.api_status = "Offline"
                # No fresh data available right now. If we already have
                # *any* previously cached rates, keep using them (better a
                # slightly stale rate than none) instead of failing outright.
                if self._currency_rates is not None:
                    return True, ""
                return False, "Error: No Internet Connection"

    def _extract_currency_code(self, unit_str):
        """Unit strings look like 'USD - US Dollar'; pull out just 'USD'."""
        return unit_str.split(" - ")[0].strip().upper()

    def _convert_currency(self, value, from_unit, to_unit):
        ok, err = self._ensure_currency_rates()
        if not ok:
            return err

        rates = self._currency_rates
        from_code = self._extract_currency_code(from_unit)
        to_code = self._extract_currency_code(to_unit)

        if from_code not in rates or to_code not in rates:
            return "Error: Unsupported Currency"

        usd_value = value / rates[from_code]
        return usd_value * rates[to_code]

    def convert(self, category, from_value, from_unit, to_unit):
        """
        Master routing function for conversions.
        Returns the converted float, or string (for Numeral Systems / errors).
        """
        # Numeral Systems are string-based end to end — route separately,
        # even when from_unit == to_unit, so output formatting stays consistent
        # (e.g. always uppercase hex, regardless of input casing).
        if category == "Numeral Systems":
            return self._convert_numeral(str(from_value), from_unit, to_unit)

        # For every other category, the input must be a valid, finite float.
        try:
            val_float = float(from_value)
        except (ValueError, TypeError):
            return "Error: Invalid Input"

        if math.isnan(val_float) or math.isinf(val_float):
            return "Error: Invalid Input"

        if from_unit == to_unit:
            return self._clean_number(val_float)

        try:
            if category == "Temperature":
                result = self._convert_temperature(val_float, from_unit, to_unit)
            elif category == "Fuel":
                result = self._convert_fuel_economy(val_float, from_unit, to_unit)
            elif category == "Currency":
                result = self._convert_currency(val_float, from_unit, to_unit)
            elif category in self.rates:
                result = self._convert_multiplier(category, val_float, from_unit, to_unit)
            else:
                return "Error: Unknown Category"

            # Prevent extreme floating point drift for numerical results.
            # (No-op for very large magnitudes like light-years/parsecs, where
            # a float's ~15-17 significant digits leave no fractional part to
            # round — that's expected and harmless.)
            if isinstance(result, float):
                return self._clean_number(round(result, 12))
            return result

        except (KeyError, ValueError) as e:
            return f"Error: {str(e)}"
        except Exception:
            # Catch-all so an unexpected internal error never leaks a raw
            # Python traceback/message to the GUI layer.
            return "Error: Conversion failed"

    def _clean_number(self, value):
        """
        Normalizes numeric output the way professional converters do:
        whole-valued results return as int (1.0 -> 1), genuine decimals
        stay as float (0.5 stays 0.5), and -0.0 is normalized to 0.
        This only touches display shape — full precision is preserved
        for any value that isn't exactly whole.
        """
        if not isinstance(value, float):
            return value

        if value == 0:
            return 0

        if value.is_integer():
            return int(value)

        return value

    def _convert_multiplier(self, category, value, from_unit, to_unit):
        """Handles standard multiplication/division-based conversions."""
        units_dict = self.rates[category]["units"]

        if from_unit not in units_dict or to_unit not in units_dict:
            raise ValueError("Unit not found in category")

        from_factor = units_dict[from_unit]
        to_factor = units_dict[to_unit]

        # Convert starting unit to the Base Unit, then Base Unit to target unit
        base_value = value * from_factor
        return base_value / to_factor

    def _convert_temperature(self, value, from_unit, to_unit):
        """Handles temperature scale math formulas with absolute zero checks."""
        # Small tolerance to absorb floating-point round-trip drift right at
        # absolute zero (e.g. via Rankine/Fahrenheit chains).
        ABS_ZERO_EPSILON = 1e-9

        # 1. Convert to a common base (Celsius)
        if from_unit == "Celsius":
            celsius = value
        elif from_unit == "Fahrenheit":
            celsius = (value - 32) * 5 / 9
        elif from_unit == "Kelvin":
            celsius = value - 273.15
        elif from_unit == "Rankine":
            celsius = (value - 491.67) * 5 / 9
        elif from_unit == "Réaumur":
            celsius = value * 5 / 4
        else:
            raise ValueError("Unknown starting temperature unit")

        if celsius < -273.15 - ABS_ZERO_EPSILON:
            return "Error: Below Absolute Zero"

        # 2. Convert from Celsius to Target Unit
        if to_unit == "Celsius":
            return celsius
        elif to_unit == "Fahrenheit":
            return (celsius * 9 / 5) + 32
        elif to_unit == "Kelvin":
            return celsius + 273.15
        elif to_unit == "Rankine":
            return (celsius + 273.15) * 9 / 5
        elif to_unit == "Réaumur":
            return celsius * 4 / 5
        else:
            raise ValueError("Unknown target temperature unit")

    def _convert_fuel_economy(self, value, from_unit, to_unit):
        """Handles inverse fuel economy math (e.g. L/100km inversely maps to mpg)."""
        if value < 0:
            return "Error: Invalid Input"

        # 1. Convert to base (km/L)
        if from_unit == "Kilometers per liter (km/L)":
            kml = value
        elif from_unit == "Liters per 100 kilometers (L/100km)":
            if value == 0:
                return "Error: Div by Zero"
            kml = 100.0 / value
        elif from_unit == "Miles per gallon (US)":
            kml = value / 2.35214583
        elif from_unit == "Miles per gallon (UK)":
            kml = value / 2.82480936
        else:
            raise ValueError("Unknown starting fuel unit")

        # 2. Convert from base to target
        if to_unit == "Kilometers per liter (km/L)":
            return kml
        elif to_unit == "Liters per 100 kilometers (L/100km)":
            if kml == 0:
                return "Error: Div by Zero"
            return 100.0 / kml
        elif to_unit == "Miles per gallon (US)":
            return kml * 2.35214583
        elif to_unit == "Miles per gallon (UK)":
            return kml * 2.82480936
        else:
            raise ValueError("Unknown target fuel unit")

    def _convert_numeral(self, value_str, from_unit, to_unit):
        """Handles Base-X string parsing, safely handling negative numbers."""
        value_str = value_str.strip().upper()

        # 1. Parse string to base-10 integer
        try:
            if "Binary" in from_unit:
                base_10_int = int(value_str, 2)
            elif "Hexadecimal" in from_unit:
                base_10_int = int(value_str, 16)
            elif "Octal" in from_unit:
                base_10_int = int(value_str, 8)
            elif "Decimal" in from_unit:
                if "." in value_str:
                    # Fractional decimal input (e.g. "10.5") — truncate
                    # toward zero like a programmer calculator would, but
                    # only take the float() path when a decimal point is
                    # actually present. This avoids silently losing
                    # precision on large whole-number strings (float only
                    # carries ~15-17 significant digits, unlike Python's
                    # arbitrary-precision int).
                    base_10_int = int(float(value_str))
                else:
                    base_10_int = int(value_str, 10)
            else:
                return "Error: Unknown starting numeral system"
        except (ValueError, OverflowError):
            # ValueError covers bad characters and NaN-to-int conversion.
            # OverflowError covers int(float('inf')), which ValueError
            # alone does not catch and would otherwise crash the caller.
            return "Error: Invalid Characters"

        # Separate sign so negative numbers don't corrupt Python's
        # bin()/hex()/oct() prefix slicing (e.g. bin(-5) == '-0b101').
        sign = "-" if base_10_int < 0 else ""
        abs_val = abs(base_10_int)

        # 2. Format positive magnitude and stitch the sign back on
        if "Binary" in to_unit:
            return sign + bin(abs_val)[2:]
        elif "Hexadecimal" in to_unit:
            return sign + hex(abs_val)[2:].upper()
        elif "Octal" in to_unit:
            return sign + oct(abs_val)[2:]
        elif "Decimal" in to_unit:
            return str(base_10_int)
        else:
            return "Error: Unknown target numeral system"