
# Dimensions: (Length, Time, Mass)
# Each unit contains a conversion factor and dimension.

UNITS = {
    "one":   (1.0, (0, 0, 0)),
    "m^3":   (1.0, (3, 0, 0)),
    "kg/m^3": (1.0, (-3, 0, 1)),
    "Pa":    (1.0, (-1, -2, 1)),
    "W":     (1.0, (2, -3, 1)),
    "m":     (1.0, (1, 0, 0)),
    "km":    (1000.0, (1, 0, 0)),
    "cm":    (0.01, (1, 0, 0)),
    "s":     (1.0, (0, 1, 0)),
    "min":   (60.0, (0, 1, 0)),
    "h":     (3600.0, (0, 1, 0)),
    "kg":    (1.0, (0, 0, 1)),
    "g":     (0.001, (0, 0, 1)),
    "m^2":   (1.0, (2, 0, 0)),
    "m/s":   (1.0, (1, -1, 0)),
    "km/h":  (1000.0 / 3600.0, (1, -1, 0)),
    "m/s^2": (1.0, (1, -2, 0)),
    "N":     (1.0, (1, -2, 1)),
    "J":     (1.0, (2, -2, 1)),
}


def get_unit(unit):
    if unit not in UNITS:
        raise ValueError(f"UNKNOWN_UNIT: {unit}")

    return UNITS[unit]
