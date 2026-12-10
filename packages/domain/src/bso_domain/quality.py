"""Which pixel flags make an observation unusable. One rule, shared by the worker and the API."""

# Sentinel-2 L2A scene classification (SCL) classes.
S2_SCL_OBSCURED = (3, 8, 9, 10)  # cloud shadow, cloud medium/high probability, thin cirrus
S2_SCL_INVALID = (1,)            # saturated or defective
S2_SCL_UNKNOWN = (0,)            # no classification
S2_SCL_DOUBTFUL = (2, 7)         # terrain/cast shadow, unclassified: kept by the method, reported apart

# Landsat Collection 2 QA_PIXEL bits (the bit table each item declares).
LANDSAT_QA_FILL = 0
LANDSAT_QA_OBSCURED = {"dilated_cloud": 1, "cirrus": 2, "cloud": 3, "cloud_shadow": 4}
