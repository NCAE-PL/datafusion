
# Loading package ---------------------------------------------------------

library(stringr)
library(dplyr)
library(tidyr)
library(purrr)
library(logr)
library(h3jsr)
library(sf)
library(stringdist) 
sf::sf_use_s2(FALSE) 

# Config validator and loader ---------------------------------------------

config_yml_validation <- function(){
  source("yml_validation.R")

  config_to_env(file_name = "config.yml")
  yml_validator()
}

# Ceeb_joining ------------------------------------------------------------

run_merging_data <- function(ceeb_classes, ceeb_devices, buildings_report){

tmp <- file.path(tempdir(), "test.log")
lf <- log_open(tmp)
source("ceeb_cooking_function.R")

klasy_df <- ceeb_classes
urzadzenia_df<- ceeb_devices
bdot <- buildings_report


urzadzenia <- 
  ceeb_cleaner(data = urzadzenia_df, 
               numer_addr = ceeb_number_col, 
               street_addr = ceeb_street_col,
               new_numer_addr = bdot_number_col, 
               new_street_addr = bdot_street_col,
               na_filter_col = ceeb_important_col,
               log_file = expanded_logs)
klasy <- 
  ceeb_cleaner(data = klasy_df, 
               numer_addr = ceeb_diverge, 
               street_addr = ceeb_street_col,
               new_numer_addr = bdot_number_col, 
               new_street_addr = bdot_street_col,
               na_filter_col = ceeb_summary,
               log_file = expanded_logs)
klasy <- 
  klasy_df_creatior(data = klasy, 
                    summary_var = ceeb_summary,
                    divice_class = ceeb_class_col) 
ceeb_all <- 
  merge_ceebs_raports(urzadzenia = urzadzenia,
                      klasy = klasy,
                      by_cols = ceeb_merger,
                      kociol_filter = ceeb_boiler,
                      col_kociol = ceeb_device_col)
ceeb_all <- 
  impute_nmb_divice(data = ceeb_all, 
                    nmb_divice = ceeb_nmb_col, 
                    using_device = ceeb_eksp_col, 
                    higher_var = ceeb_eksp_col) 

log_print("Ceeb's reports are cleaned and merged")


# Address cleaning --------------------------------------------------------

source("clean_address_functions.R")

bdot <- 
  remove_abb(data = bdot, 
             street_var = bdot_street_col)
ceeb_all <- 
  remove_abb(data = ceeb_all, 
             street_var = bdot_street_col)
ceeb_all$duplication_id <- NA
log_print("Abbrevations in address is removed")

flags_list <- 
  address_flag_list(data = bdot, 
                    street_name = bdot_street_col, 
                    numer_var = bdot_number_col)



####### (1) Two steps to keep only real street (no number of building or flat) in ulica variable
# (a) move numbers, which arent part of street's names to numer varaible, only if numer is empty
# otherwise delete those nubers 

still_messy <- 
  clean_street_name(data = ceeb_all, 
                    street_var = bdot_street_col, 
                    numer_var = bdot_number_col, 
                    bdot_var = flags_list$street_with_number,
                    log_file = expanded_logs)


###### (1.5) Oficyna case
still_messy <- 
  oficyna_remover(data = still_messy, 
                  numer_var = bdot_number_col, 
                  deklaracja = ceeb_declare_col)

still_messy <- 
  dzialka_remover(data = still_messy, 
                  numer_var = bdot_number_col,
                  log_file = expanded_logs)
still_messy <- 
  paranthesis_remover(data = still_messy, 
                      numer_var = bdot_number_col)
log_print("Oficyna, działka and paranthesis cases removed or modified")

####### (2) working on numer variable
still_messy <- 
  with_number(data = still_messy, 
              numer_var = bdot_number_col,
              log_file = expanded_logs)



#### split by " i " in numer variable
still_messy <- 
  duplicated_by_and(data = still_messy, 
                    numer_var = bdot_number_col, 
                    duplication_id = duplication_id,
                    log_file = expanded_logs)


#### (2) c.d.
still_messy <- 
  remove_add_info(data = still_messy, 
                  numer_var = bdot_number_col)

# chceck if there is some missing pattern

still_messy <- 
  records_too_many_letter(still_messy, 
                          numer_var = bdot_number_col,
                          log_file = expanded_logs)

# in bdot numer_porzadkowy there is no space in numer variable [WARNING: always check bdot]
still_messy[[bdot_number_col]] <- 
  str_remove_all(still_messy[[bdot_number_col]], pattern = "\\s")

####### slasher_case

still_messy <- 
  slasher_case(data = still_messy, 
               numer_var = bdot_number_col, 
               lokal_var = ceeb_lokal_col, 
               bdot_slasher = flags_list$slasher_numer,
               log_file = expanded_logs)


####### (4) remove some symbols in numer variable (list isnt complete)
still_messy[[bdot_number_col]] <- 
  str_remove_all(still_messy[[bdot_number_col]], " |_|--|'|^-$|^,|\\s")


####### (5) duplicated by comma
# add new_variable which allow to make correction in liczba urządzeń i liczba mieszkań
# (by human) after duplication

still_messy <- 
  duplicated_by_comma(data = still_messy, 
                      numer_var = bdot_number_col, 
                      duplication_id = duplication_id,
                      log_file = TRUE)


### Duplicate those records, which have symbol "-" it means the numer variable
# should be all symbols (letters or numbers) between left and right hand including
# bordering symbols only if "-" isn't occures in bdot numer_porzadkowy

# duplicated_by_dash(close_to_clean %>% filter(Numer== "107W-ZE"), numer_col, numer_with_dash, duplication_id)

clean_ceeb <- 
  duplicated_by_dash(data = still_messy, 
                     numer_var = bdot_number_col, 
                     bdot_dash = flags_list$numer_with_dash, 
                     duplication_id = duplication_id,
                     log_file = TRUE)

clean_ceeb <- 
  mieszkania_modification(data = clean_ceeb, 
                          duplication_id = "duplication_id", 
                          living_indicator = ceeb_living,
                          BorA = ceeb_declare_col, 
                          var_div2 = ceeb_nmb_col, 
                          var_div1 = ceeb_eksp_col) 
log_print("Ceeb is clean")

# Bdot modification -------------------------------------------------------

source("bdot_modification_functions.R")

# proste czyszczenie bdot
# funkcja dodająca h3 i usuwająca niepotrzebne rzeczy
# funkcja licząca potrzebne rzeczy do topsis
# topsis



bdot <- 
  simple_bdot_clean(data = bdot, 
                    street = bdot_street_col, 
                    floor = bdot_floors, 
                    pow_uzytk = bdot_pow_uzytkow, 
                    pow_area = bdot_obrys)

bdot_prep <- 
  add_h3(data = bdot, 
         detail_build = bdot_detail, 
         exluded_build = h3_excluded_type,
         geom_var = bdot_geom_var, 
         coord_name = coord_system,
         h3_col = h3_name, 
         resolution = h3_resolution)

log_print("H3 is added to data")

bdot_clss <- 
  prep_to_evaluation(data = bdot_prep, 
                     heat_ind = bdot_heat, 
                     area = bdot_pow_uzytkow, 
                     h3_col = h3_name,
                     heat_dist = heat_distance,
                     gini_indicator = gini_in_topsis, 
                     lorenz_gini = gini_lorenz, 
                     method_gini = gini_method)
log_print("Data is prepared for multi-criteria evaluation")


# do zmiany jak podejść, gdy brak gini albo destymulanty
final_results <- 
  miernik_syntetyczny(data = bdot_clss, 
                      var_stymulanta = c("heat_connectivity", "neighboor"), # heat_connectivity, alternative_connectivity - continous
                      # var_destymulanta = "gini", 
                      classification = TRUE,
                      method = classification_method)
log_print("Multi-criteria is evaluated")

razem <- 
  prep_final_h3(data_h3 = bdot_prep,
                data_res = final_results,
                bdot_data = bdot,
                join_h3 = h3_name,
                bdot_id = bdot_id,
                geom_var = bdot_geom_var,
                coord_system = coord_system,
                h3_resolution = h3_resolution)


log_print("All records in data has multi-criteria  classification")
# Merging_shapes ----------------------------------------------------------


log_print("Starting merging shapes")
# to co jest usuwane na potrzeby libzefir (nie podlega inwentaryzacji)
bdot_divided <- 
  divide_inw_bdot(data = razem,
                  divide_var = bdot_detail, 
                  divide_values = non_inventory_build, 
                  col_to_keep = bdot_col_output,
                  ulica = bdot_street_col,
                  numer = bdot_number_col)

list_bdot <- 
  conditional_split_building(data = bdot_divided$bdot_included, 
                             cond1 = bdot_merge_var,
                             # ulica = bdot_street_col, 
                             # numer = bdot_number_col,
                             living = living_bdot,
                             geom = bdot_geom_var, 
                             id = bdot_id,
                             addr_distance = bdot_addr_distance)


final_living <- 
  merge_building(data = list_bdot$living, 
                 merge_var = bdot_merge_var, 
                 id = bdot_id, 
                 geom = bdot_geom_var, 
                 bdot_key = "bdot_key",
                 addr_distance = bdot_addr_distance,
                 aggr_var = bdot_sum_var, 
                 addr_var = bdot_addr_var, 
                 bin_var = bdot_binary_var,
                 living = TRUE,
                 log_file = expanded_logs)

# complex_distance - maksmalna odległość w metrach, która określa czy budynki
# mogą tworzyć kompleks budynków, począwszy od budynku adresowego
final_non_living <- 
  merge_building(data = list_bdot$non_living, 
                 merge_var = bdot_merge_var, 
                 distance = bdot_addr_distance, 
                 id = bdot_id, 
                 geom = bdot_geom_var, 
                 bdot_key = "bdot_key",
                 addr_distance = bdot_addr_distance,
                 aggr_var = bdot_sum_var, 
                 addr_var = bdot_addr_var, 
                 bin_var = bdot_binary_var,
                 living = FALSE,
                 complex_distance = complex_distance,
                 log_file = expanded_logs)


log_print("Shapes are merged")
# Final postprocessing ----------------------------------------------------


pyszny_bdot <- 
  create_pyszny_bdot(data_ready = list_bdot$ready_data,
                     data_living = final_living,
                     data_nonliving = final_non_living,
                     data_excluded = bdot_divided$bdot_excluded)
# Bdot join ceeb ----------------------------------------------------------


source("joining_functions.R")

merged_res <- 
  magic_join(bdot = pyszny_bdot, 
             ceeb = clean_ceeb, 
             key_joiner = "bdot_key", 
             var_sim = "ulica_mod", 
             numer_var = bdot_number_col, 
             ulica_var = bdot_street_col,
             method = string_method, 
             max_Dist = string_max_distance, 
             string_param = string_param) 


correction_res <- 
  imperio(data = merged_res$merged_data, 
          bdot_cols = colnames(merged_res$non_merged_data1),
          decl_ceeb = ceeb_declare_col, 
          living_ind = ceeb_living,
          non_living_ind = ceeb_non_living,
          key_joiner = "bdot_key",
          id_col = "merged_id",
          bdot_build_type = bdot_merge_var,
          ceeb_build_type = var_ceeb,
          ceeb_single = ceeb_single,
          ceeb_other = ceeb_other,
          ceeb_multi = ceeb_multi,
          ceeb_multi_order = multi_order,
          ceeb_single_order = single_order,
          ceeb_other_order = other_order,
          ceeb_nonliving_order = nonliving_order)
log_print("Data frames has been joined")

log_print(paste("Number of non merged building data is: ",
                (nrow(correction_res$non_merged_data)+
                   nrow(merged_res$non_merged_data1)), sep = ""))
log_print(paste("Number of non merged ceeb data is: ",
                nrow(merged_res$non_merged_data2), sep = "")) 

log_close()
return(list(merged_bdot_ceeb=correction_res$merged_data))
}
