# Design Rationale

## Contents

- [Introduction](#introduction)
- [KIUT data processing](#kiut-data-processing)
- [BDOT10k data processing](#bdot10k-data-processing)
- [CEEB data processing](#ceeb-data-processing)
- [Address cleaning](#address-cleaning)
- [CEEB–BDOT10k data integration](#ceebbdot10k-data-integration)
- [Heat source analyzer](#heat-source-analyzer)
- [Sampling frame creation](#sampling-frame-creation)
- [Sampling](#sampling)
- [Estimation](#estimation)
- [Aggregates](#aggregates)

### **Introduction**

Datafusion was originally developed for the zefir library, its subsequent iteration,
zefir-lib, and analyses conducted at the local-government level. Consequently, many of
the decisions underlying Datafusion and its data-processing logic were driven by the
requirements and constraints of optimizations performed using zefir.

Fields that can be modified
in the configuration are denoted as follows: configuration `file_name.parameter`. A
parameter may be a subset of another parameter; however, for the sake of conciseness and
readability, only the name of the file in which the specified value can be found is shown.

### **KIUT data processing**

This module analyzes raster data representing the routes of various types of utility
networks. However datafusion only use information about the gas and district-heating
networks. The procedure for adding network-connectability information is as follows:

- Create bounding boxes for the area of a given local authority, whose geometry is
  retrieved from PRG. The resulting tiles are divided into multiple smaller tiles. The
  parameters controlling this operation are `kiut_config.bbox_size` and
  `kiut_config.image_size`. The final bounding-box size may differ between local
  authorities.
- Within each small bounding box, determine whether the overall fraction of non-background
  pixels is greate than or equal to `kiut_config.grid_existence_threshold`. If so, the tile
  is considered empty and not processed further.
- Next, analyze the tile using the specified RGBA colors defined in
  `layers.LAYERS_COLORS` and `layers.LAYERS_COLORS_LAW`. Every pixel must be classified
  either as background or as a pixel belonging to one of the layers. No other
  classifications are permitted.
- A layer is considered present within a given bounding box if its share is equal to or
  greater than `kiut_config.grid_existence_threshold`. The same parameter determines
  both layer representation and whether a tile is empty.
- The bounding box is converted into a geometry together with information indicating
  whether a given KIUT layer was detected within it. Multiple tiles may be created for
  the same area.
- The geometry is stored in EWKB format as a MultiPolygon in the EPSG:2180 coordinate
  reference system.

### **BDOT10k data processing**

Before the `building_report` data is integrated with CEEB data, it undergoes three
operations, two of which have a significant impact on the final Datafusion output. Their
purpose is to determine which non-residential buildings are subject to inventory. This
is equivalent to marking them as heated buildings with a specific but unknown heat
demand.

The first operation is straightforward. Records whose
`funkcja_szczegolowa_budynku` value is included in
`bdot_params.non_inventory_build` are assigned the value `"nie"` in column name 
`inwentaryzacja`. This group also includes heated buildings whose heat-demand characteristics
and usage profiles require individual treatment and cannot be generalized into broader
categories. Examples include stadiums, sports halls, department stores, and swimming
pools.

The second operation, which directly affects the output, merges records when specific
conditions are met. Records are grouped by address. If only one residential or one
non-residential building is present at an address, the corresponding records are not
modified. However, if more than one building representing a residential or
non-residential function is present at an address, those records are merged. The
representation condition is evaluated separately for the two functions. This means that
the merging process may apply only to the residential buildings, while a single
non-residential building remains unchanged. This follows from the availability of the
`typ_deklaracji` field in CEEB, which indicates the building function.

The starting point of the merging procedure is to identify the record with the shortest
distance to the address point, as given by `bdot_addr_distance`. In the event of a tie,
which is effectively possible only when the address point directly touches the boundary
of two or more geometries, a record is selected at random. Records that share the same
`nazwa_funkcji_ogolnej` value as the address-bearing building proceed to the next stage.
The remaining records receive the value `"non_join"` in status and are consequently
excluded from the inventory process.

This is because building and CEEB data are integrated without detailed information about
the type of activity conducted in a building. A restrictive assumption is adopted that
a CEEB declaration applies only to the address-bearing building or to a building complex
that includes the address-bearing building. The purpose of this procedure is to construct
such a building complex.

The second condition for merging records is that the distance between consecutive
buildings forming the complex must not exceed `merge_config.complex_distance`, whose
default value is 10 metres. Records that do not satisfy this condition receive the value
`"non_join"` in `status`. Records that satisfy both conditions are merged. Their geometries
are combined and selected numerical features are summed. As a result, the number of
floors in the new record has no meaningful interpretation. Text values and unique
numerical values, such as
`wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy`, are taken from the
address-bearing building.

This approach was intended to account for the fact that some decisions concerning
thermal modernization are made jointly for several buildings, for example because the
buildings have the same owner.

The third procedure in this module is auxiliary and is not currently used. It calculates
the potential for connection to a district-heating network. It is a remnant of an attempt
to identify areas with the highest connection potential without considering the
technical capacity of the transmission network.

Hexagons are used to calculate this parameter because they allow spatial information to
be aggregated. Their distinctive property is that the distance between the centers of
adjacent hexagons is constant, so no direction is favored. The hexagon resolution is set
in `merge_config.h3_resolution` and should be adjusted to the size of the local authority.
Connection potential is evaluated using the Technique for Order Preference by Similarity
to Ideal Solution (TOPSIS), based on two benefit criteria:

- `heat_connectivity`, calculated as the building area within a given hexagon divided by
  the distance to the nearest hexagon for which half of the area has the value True in
  `heat_connected`;
- `neighboor`, calculated as the `median heat_connectivity` value of neighboring hexagons.

> [WARNING]
> During the analyses, a cost criterion based on the Gini coefficient was also developed.
> It was calculated with respect to area and was intended to penalize situations in which
> the heated area belonged to only a few large buildings. In such cases, the value of
> `heat_conncectivity` depended on decisions made by one or a small number of entities.
> Unfortunately, this introduced discontinuities in `h3_connectivity`, and further work on
> the issue was abandoned. It is therefore recommended that
> `merge_config.gini_in_topsis` remain set to false.

A hexagon's connection-potential class is determined by comparing its TOPSIS score with
the mean and with plus or minus one standard deviation. Hexagons with scores above the
mean are classified as potentially connectable. The resulting indicator favors areas
with a large heated area located near an extensive district-heating network.

This parameter should be used with caution because Datafusion does not include a
mechanism for verifying the continuity of a potential connection to the district-heating
network. If the parameter is used in an analysis, the user should perform an independent
visual assessment using the building data `pyszny_bdot`.

### **CEEB data processing**

This stage performs several basic cleaning operations that subsequently make it possible
to integrate the two CEEB tables. First, records with missing values in fields listed in
`ceeb_params.ceeb_summary` are removed. By default, these fields are `Typ_deklaracji`,
`ulica`, `numer_porzadkowy`, and `Klasa_kotła`.

The table containing boiler-class information is reshaped from long to wide format. The
resulting features contain the number of occurrences of each boiler class at a given
address. The two CEEB tables are then joined by address, but only where the heat sources
are solid-fuel boilers identified by `ceeb_boiler`. There is no need to adjust the number
of devices within individual classes because the `heat_source_analyzer` module uses a
single representation of this information.

Finally, the following corrections are applied to missing or logically inconsistent
values:

- The number of installed devices cannot exceed the number of devices in operation. The
  direction of the correction depends on `preferred_count_source`. Two corrections are
  possible:
  - `ceeb_eksp_col` is decreased to the value of `ceeb_nmb_col`;
  - `ceeb_nmb_col` is increased to the value of `ceeb_eksp_col`.
- A special case occurs when both `ceeb_eksp_col` and `ceeb_nmb_col` are zero. Both
  attributes are then set to 1.
- Missing values in `ceeb_eksp_col` and `ceeb_nmb_col` are imputed from the other field
  whenever possible. If both fields are missing, both missing values are replaced with 1.
- Device purpose, represented by `ceeb_cwu` and `ceeb_co`, is handled similarly to the
  device count. Where possible, one field is imputed from the other. If both values are
  missing, the value `"Tak"` is assigned, meaning that the source is used for both central
  heating and domestic hot water.
  
### **Address cleaning**

The purpose of this module is to standardize addresses in order to maximize the 
effectiveness of integrating CEEB data with building data. Many operations in this 
procedure use regular expressions, which can be easily updated to improve precision 
or account for new cases. The regular expressions used by the module are located in 
`regex_patterns.py`.

Users who want to understand the complete data-cleaning workflow should review the 
relevant scripts and function documentation. Two procedures require a more detailed 
explanation:

- Full words are replaced with abbreviations because abbreviations are used by the 
PRG Addresses service. The conversion is performed in this direction because the 
masculine and feminine forms of an abbreviation are identical.
- In many cases, managers of multi-family buildings that use the same heat source 
submit only one CEEB record covering several buildings. This is done by entering 
multiple address numbers in the building-number field. Hyphens, commas, or conjunctions 
may be used. Datafusion supports the variants encountered by the authors in the past, 
as well as certain special cases that may occur. The number of possible variants is 
very large, so it is not feasible to implement an exception for every case. Nevertheless, 
the required correction appears to be applied successfully to a significant proportion of 
addresses.

One potential issue in this area concerns the correction of address-number ranges 
containing hyphens. For example, the correct range may be `"20-26"`, while the submitted 
values are `"20-22"` and `"24-26"`. The consequences of such errors are limited because 
heat-source information is aggregated, meaning that a heat source cannot have a share 
greater than 100%, and any nonexistent addresses created during processing will not be 
matched with building data.

The procedure for correcting street names referring to patrons is formally located 
in the data-integration module, but logically belongs to address standardization. 
This is one of two such cases. Its purpose is to expand or complete CEEB street names 
that do not contain the patron's full given name and surname, for example when the given 
name is abbreviated or only the surname is provided.

The currently implemented method does not support double given names or titles. It 
treats every word except the first as part of the surname, while the first character 
sequence is interpreted as the beginning of the given name.

### **CEEB-BDOT10k data integration**

This module integrates CEEB and BDOT10k data using standardized addresses. 
The procedure consists of three steps:

1. deterministic matching;
2. similarity-based matching;
3. correction of the resulting matches using `typ_deklaracji` and 
building-type information from CEEB and BDOT10k.

Similarity-based matching uses a cosine n-gram method, in which the 
numerator is the dot product of the n-gram vectors and the denominator is 
the product of their lengths. A weighted mean is calculated, subject to an 
additional similarity-threshold constraint.

The method is not currently fully configurable because the weights are hard-coded 
as constant values in the `NGramConfig` function argument. The remaining parameters 
can be changed in the configuration file:

- `merge_config.string_param1` is a unigram by default. 
It has a weight of 2/3 and uses the similarity threshold defined by `merge_config.threshold1`, 
whose default value is 0.1.
- `merge_config.string_param2` is a bigram by default. It has a weight of 1/3 and 
uses the similarity threshold defined by `merge_config.threshold2`, whose default 
value is 0.2.

Records are matched if they satisfy at least one of the two threshold conditions 
and represent the best available match. In the current implementation, this is 
described as the minimum indicator value. This configuration was developed through 
testing and provided the best compromise between a restrictive approach to false positives 
and the retention of true positives.

The final operation corrects matches using the residential-building type recorded in 
CEEB (`var_ceeb`). There are two main procedures: one for residential buildings 
and another for non-residential buildings.

For records classified as residential according to the CEEB declaration, 
the procedure iteratively checks whether a particular building type occurs among the 
matched records at a given address. If it does, the CEEB record is treated as matched to 
that specific building record, and the remaining matches are classified as false positives. 
The priority order for individual building types is defined in 
`joining_params.single_order`, `joining_params.multi_order`, and `joining_params.other_order`.

The procedure for non-residential buildings works in the opposite direction. 
It first determines which residential-building types a CEEB record cannot be matched to. 
During the first iteration, the restriction applies to every residential-building type. 
In subsequent iterations, successive entries are removed from `nonliving_order`.

#### Potential improvements

- Include data from the Central Register of Building Energy Performance in the 
data-cleaning and integration procedure. This would make it possible to exclude 
many buildings from the inventory process.
- Include non-residential building functions from CEEB when correcting matches.

### **Heat source analyzer**

The purpose of this module is to determine which devices provide central heating 
and domestic hot water in a given building. 
Several important assumptions are applied during data processing and affect 
the final result:

- Single-family and non-residential buildings may have no more than one device type 
providing a particular type of heat.
- For multi-family buildings, the maximum number of devices is equal to the estimated 
number of dwellings. The number of dwellings is estimated by dividing `pow_uzytkowa_m2` 
by `merge_config.avg_flat`, which represents the average dwelling area in a given county.
- If no solid-fuel boiler class is available, a manually fed boiler is assigned 
class 3 and an automatically fed boiler is assigned class 4.
- Class 5 and Ecodesign boilers are subsequently classified as 
`New solid fuel boiler (Class 5/Ekoprojekt)`. All other boilers are classified 
as `Old solid fuel boiler (Class 4 or below)`. The latter category also includes 
devices such as cooking ranges, tiled stoves, and fireplaces.
- Every building must have a device that provides central heating and domestic hot 
water. Datafusion assumes that there are no vacant buildings because it is difficult 
to reliably identify buildings that are not heated even though they would normally be 
expected to be heated.
- `joining_params.cwu_hierarchy` and `joining_params.co_hierarchy` determine which 
device is selected when the number of declared heat sources exceeds the maximum 
number of devices allowed for a given building.
- For multi-family buildings, a naive independence assumption is applied to the 
occurrence of devices providing central heating and domestic hot water. This is 
necessary because CEEB contains aggregated information about the heat sources present 
in a building.

The independence assumption produces many device-pair fractions with very small 
shares. A mechanism is therefore used to remove device pairs whose shares fall 
below `bdot_params.trash_threshold`. The process is iterative. The fraction 
associated with each removed pair is distributed equally among the remaining device 
pairs.

### **Sampling frame creation**

The requirements of zefir-lib and the analyses performed with it had a major influence 
on the construction of the sampling frame. Some technologies, such as solar thermal 
collectors, were not supported. These technologies therefore had to be replaced with 
reasonably similar alternatives. Solar thermal collectors, for example, were replaced 
with electric heating through `postprocessing.solar_to_electric`.

The most important requirement was to reduce the number of potential zefir zones 
used in its original implementation. Thresholds representing fractions of the total 
were therefore introduced through `postprocessing.threshold_a_ratio` and 
`postprocessing.threshold_b_ratio`. If a particular combination of central-heating 
and domestic-hot-water sources falls below the specified fraction, the domestic-hot-water 
device is replaced with the central-heating device type. No operation is performed when the 
central-heating and domestic-hot-water sources are already the same.

At this stage, the final value of `rodzaj_budynku` is assigned and corrections are 
applied to `pow_uzytkowa_m2`:

- Buildings with a residential function and `typ_deklaracji` A are processed 
without modification.
- Buildings with a non-residential function and `typ_deklaracji` B are processed 
without modification.
- For buildings belonging to `postprocessing.tourism_functions` and having 
`typ_deklaracji` A, `typ_deklaracji` is changed to B.
- Other buildings with a non-residential function and `typ_deklaracji` B are discarded.
- A residential building with `typ_deklaracji` B, regardless of whether 
`typ_deklaracji` A is also present, is assigned `rodzaj_budynku` equal to `inny`. 
In addition:
  - if it is a single-storey building, the record with `typ_deklaracji` B 
  receives half of `pow_uzytkowa_m2`;
  - if it is a multi-storey building, the record with `typ_deklaracji` B 
  receives `pow_obrysu`.

One of the most important functions in the module that creates `operat_losowania` 
is `postprocessing.building_kind`, which defines how a building function is 
mapped to `rodzaj_budynku`. First, `rodzaj_budynku` is assigned using `by_general`, 
which refers to `nazwa_funkcji_ogolnej`. The remaining records are then assigned values 
using `postprocessing.by_specific`, which reflects the values in `funkcja_szczegolowa_budynku`. 
Buildings that are not assigned to any category receive the value `inny`.

The sampling frame contains all buildings that were present in BDOT10k. 
However, not all of them are eligible for sampling. The following buildings are excluded:

- Heated buildings with an unknown heat source. This results in incomplete population coverage.
- Buildings included in `postprocessing.nie_ujęte` within `postprocessing.building_kind`. 
These are buildings that are either not heated or whose usage profile and total 
heat demand cannot be generalized into more compact categories.
- Buildings with the value `nie` in `inwentaryzacja`, as assigned through 
`bdot_params.non_inventory_build`.
- Buildings with the value `non_join` in `status`. These are non-residential 
buildings that occur at the same address as a residential building when only 
`typ_deklaracji` A is present.

An additional assumption in Datafusion is that there are no vacant buildings. 
There are two reasons for this assumption: the requirements of zefir-lib and the 
difficulty of identifying vacant buildings.

#### Potential improvements

Residential buildings with another function, meaning buildings with both declaration 
type A and declaration type B, require additional handling. The area allocated to 
part B should be subtracted from the residential area. Alternatively, a new building 
type could be introduced. Building functions could also be assigned using a combination 
of CEEB and BDOT10k data.

### **Sampling**

#### Original concept

Although the cost of performing a visual, remote inventory is low, it still 
represents a significant constraint. A complete census was therefore never 
considered feasible. The main challenge in designing the sampling scheme was 
the number of characteristics that are or may be associated with the heat-demand 
class, such as building function, heat source, and distance from the district-heating 
network. In addition, the city's topography was considered an indirect characteristic 
worth including.

This resulted in a large number of strata with small populations, especially 
among buildings with functions such as offices and services, where usable 
floor area varied considerably. The minimum sample size (MSS) per stratum was 
set at 20-30. This decision was based on the assumption that eliminating sampling 
error in small strata with high variance in usable floor area would improve the 
overall precision of the study more than doing so in large strata with low variance 
in usable floor area. It was also assumed that buildings within some of the larger 
strata would have similar heat-demand standards, for example multi-family buildings 
connected to a district-heating network.

The city's topography was incorporated using the cube method applied to the geographical 
coordinates of each building's centroid. Probability proportional to size (PPS) sampling 
was applied using building area as the size measure because this characteristic was assumed 
to be directly correlated with the building's total heat demand.

#### Multiway stratification

The first improvement to this sampling scheme was to apply the cube method to 
the characteristics used to stratify the population, in addition to building type. 
This removed the need to define an MSS and reduced the overall sample size while 
preserving the representativeness of characteristics that had previously been used 
for stratification.

It should be noted that the representation of the city's topography could deteriorate 
because the method also had to balance additional variables.

#### Datafusion

When the sampling module was migrated from R to Python, the lack of a cube-method 
implementation in Python became a problem. The solution was to return to full 
stratification and reintroduce the MSS through `postprocessing.mss_s`. The city's 
topography was incorporated using the Local Pivotal Method (LPM), selected through 
`postprocessing.method`.

Another method considered was Generalized Random Tessellation Stratified (GRTS) 
sampling. Two factors argued against its use. First, the Python implementation of 
GRTS contained an error: the cell address was not permuted. Second, 
research indicated that its results were worse than those of the LPM, both in 
terms of spatial balance and posterior mean squared error. The only relevant 
advantage of GRTS, namely the ease of calculating second-order inclusion probabilities, 
is not important in Datafusion because the estimator's variance is not calculated.

#### Components of the sampling scheme

- `postprocessing.strata_col` defines the characteristics used as strata in the 
sampling procedure. If an external sample does not follow the default strata, 
this parameter must be changed.
- `postprocessing.size_by_stratum` defines the sample size within a stratum, but 
it is calculated using only the first characteristic listed in `postprocessing.strata_col`.
- `postprocessing.method` defines which LPM variant is used. 
The available options are `lpm1` and `lpm2`. The first method is slower but more accurate.
- `postprocessing.pps_column` defines the characteristic used to calculate 
first-order inclusion probabilities.
- `postprocessing.mss_s` defines the minimum sample size within a stratum.

Datafusion also supports importing an external sample, provided that every 
combination of the characteristics declared in `postprocessing.strata_col` is 
represented. This requirement results from the mechanism used to calculate population 
values for estimation.

#### Potential improvements

Include buildings with an unknown heat source in the sampling procedure. This may 
be useful because the heat source is correlated with the heat-demand class.

### **Estimation**

Datafusion does not calculate variance because of multiple methodological limitations: 
missing heat-source values, the sampling algorithm's use of only approximate 
second-order inclusion probabilities, the estimators being used, and domain estimation.

Sampling is performed from a sampling frame that does not cover the entire population. Consequently, the condition required for the Horvitz-Thompson estimator to be unbiased is not satisfied, because every population unit must have a positive first-order inclusion probability. A calibration estimator is used to reduce the resulting bias.

> [WARNING]
> There are reasons to believe that the missing-data mechanism is Missing Not at Random (MNAR). 
> People using lower-quality heat sources may intentionally fail to report them to CEEB. 
> In addition, heat source and heat-demand class are correlated because they share a common 
> determinant: financial resources. Datafusion currently does not contain auxiliary variables 
> that would reduce this problem to Missing at Random (MAR). The calibration estimator may 
> therefore substantially underestimate the shares of lower heat-demand classes and 
> lower-quality heat sources.

> [WARNING]
> An earlier CEEB data format provided information about the number of dwellings in a 
> building. Together with Statistics Poland data on the number of households heated using 
> district heating and gas, as well as several additional assumptions, this information 
> probably made it possible to reduce the MNAR problem substantially. If the user can obtain 
> such data, it is recommended that they construct a custom calibration estimator using data 
> from the `bdot10k`, `operat_losowania`, `termo_inwentaryzacja`, and `sampled_buildings` 
> database tables.

Python does not provide an implementation of generalized raking suitable for this 
workflow. Datafusion therefore implements a modified Iterative Proportional Fitting (IPF) 
algorithm. The original IPF method is intended for binary data. In Datafusion, 
weights are calibrated with respect to usable floor area. Importantly, the 
calibrated characteristics are almost mutually exclusive: in the worst case, only 
two calibrated characteristics have non-zero values.

This approach was considered acceptable because tests showed differences of 0-2% in 
estimated shares compared with results obtained using generalized raking. However, 
this does not demonstrate that the implemented algorithm is correct, convergent, or 
guaranteed to produce a unique solution. This concern is particularly relevant because 
the multiplier is constrained by `postprocessing.raking_bounds_operat_b` and 
`postprocessing.raking_bounds_operat_a`.

> [WARNING]
> To follow statistical methodology fully, it is recommended that the user retrieve 
> the required data from the database, using the same tables listed in the preceding 
> warning, and perform a separate estimation using generalized raking according to the 
> process described below.

The calibration estimator is used twice. The first calibration is applied to the 
sampling frame after buildings with an unknown heat source have been excluded. 
This approach is based on the theory of estimation from non-probability samples, 
where first-order inclusion probabilities are unknown.

The known population totals are derived from BDOT10k and divided by building type. 
They include the surplus resulting from the simplified processing of declaration type B 
for residential buildings. For residential buildings, the initial probabilities of entering 
the non-probability sample are calculated using the inverse propensity score. The propensity 
score is obtained from a logistic regression in which inclusion in the non-probability sample 
is modeled using the building's detailed function and network-connectability status. The 
latter characteristic is usually not statistically significant.

For non-residential buildings, an initial value of 1 is used because of their considerable 
diversity. After calibration using heated area divided by `rodzaj_budynku` and `heat_connected`, the total heated area is calculated by building type and heat source (`co_source`). These results are estimates, but they are treated as known population totals. Including `heat_connected` helps limit overestimation of the district-heating network's share. Applying the same operation to `gas_connected` would not be useful because the gas-network coverage usually exceeds 80% of a local authority's area.

> [WARNING]
> Heated area, represented in the code as `latent_area`, is calculated as 
> `pow_uzytkowa_m2` multiplied by `weight`, which represents the share of the 
> building heated by a given pair of heat sources, and by 
> `wspolczynnik_powierzchni_uzytkowej_do_powierzchni_zabudowy`. This value 
> approximates the area that should be heated, not the actual heated area, which 
> is lower for reasons such as unheated stairwells.

The second calibration of weights is performed during sample-based estimation. 
After the calibration, Datafusion estimates:

- shares within each thermal-modernization class and building type, corresponding 
to an aggregate in zefir-lib;
- total heat demand;
- usable floor area;
- building footprint area;
- district-heating network-connectability indicators.

> [WARNING]
> Because the missing-data mechanism may be MNAR, using estimated values as known 
> population totals will bias the point estimator. If this is unacceptable, the 
> user must construct a custom estimator. The authors of Datafusion have not defined the 
> appropriate form of such an estimator.

### **Aggregates**

First, it should be noted that one operation performed in the estimation module 
logically belongs to the final step, namely aggregate creation. This operation 
calculates the maximum nominal photovoltaic capacity, `postprocessing.max_nominal_power_pv`, 
as 50% of the building footprint area multiplied by the electricity production of 1 m2 of 
photovoltaic panels in kWh, defined by `postprocessing.pv_power`.

The remaining operations are performed in `protostrefy.py` and include calculations 
of electricity consumption by building type:

- For residential buildings, data on total electricity consumption in the 
residential sector, `postprocessing.ee_total`, is publicly available. 
Electricity consumption is therefore allocated between single-family and multi-family 
building aggregates in proportion to usable floor area. The calculation also uses 
`postprocessing.ee_factor`, which represents the greater intensity of electrical-appliance 
use per m2 in multi-family buildings.
- For other building types, total electricity-consumption data is less readily 
available, and there is no straightforward mapping to the remaining building categories. 
Each remaining building type therefore has a separate electricity-demand intensity per m2 
defined in `postprocessing.ee_intensity`.
- The calculation of electricity demand for heating accounts for the shares of heat 
pumps and electric heaters in a given aggregate, device efficiencies defined in 
`postprocessing.heat_pump` and `postprocessing.electric_heater`, and the aggregate's 
heat demand.

A degree of inconsistency may occur because the device share is calculated using 
usable floor area rather than heat demand. This occurs when heat demand is first 
calculated for several demand classes and is subsequently aggregated into a smaller 
number of classes.

Finally, because `ee_demand_[kwh]` is calculated as `postprocessing.ee_total` 
minus `ee_heat_demand_[kwh]`, its value may be underestimated. 
Part of the electricity demand for heating may be covered by renewable energy sources.

