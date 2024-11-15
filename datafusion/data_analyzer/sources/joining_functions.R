
log_print("Starting joining procedure")

prepare_data_to_join <- function(data, ulica_var, numer_var) {
  # browser()
  data[["ulica_mod"]] <- 
    str_to_lower(str_remove_all(data[[ulica_var]], " "))
  data[["ulica_mod"]] <- 
    str_trim(str_replace(data[["ulica_mod"]] , "^al\\.", "aleja"))
  data[[numer_var]] <- 
    str_to_lower(data[[numer_var]])
  data[["bdot_key"]] <- 
    paste(data[["ulica_mod"]] , 
          data[[numer_var]] , sep = "")
  data
}




deterministic_join <- function(data1, data2, deterministic_key, numer_var, ulica_var) {
  # browser()
  
  stopifnot(deterministic_key %in% colnames(data1),
            deterministic_key %in% colnames(data2))
  
  
  res_df <- 
    inner_join(data1, 
               data2 |> select(!all_of(c(numer_var, ulica_var, "ulica_mod"))), 
               deterministic_key, 
               relationship = "many-to-many")
  inner_key <- res_df[[deterministic_key]]
  rest_data1 <- 
    subset(data1, !data1[[deterministic_key]] %in% inner_key)
  rest_data2 <- 
    subset(data2, !data2[[deterministic_key]] %in% inner_key)
  list(ready_df = res_df,
       rest_df1 = rest_data1,
       rest_df2 = rest_data2)
}

magic_join <- function(bdot, ceeb, key_joiner, var_sim, numer_var, ulica_var,
                       method, max_Dist, string_param) {
  # browser()
  ceeb_to_join <- 
    prepare_data_to_join(data = ceeb, 
                         ulica_var = ulica_var, 
                         numer_var = numer_var)
  bdot_to_join <- 
    prepare_data_to_join(data = bdot, 
                         ulica_var = ulica_var, 
                         numer_var = numer_var)
  
  
  first_operation_res <- 
    deterministic_join(bdot_to_join, ceeb_to_join, key_joiner, numer_var, ulica_var)
  log_print("Deterministic join - done")
  
  second_operation_res <- 
    similarity_join(data_target = first_operation_res[["rest_df1"]],
                    data = first_operation_res[["rest_df2"]],
                    var_sim = var_sim,
                    var_numer = numer_var,
                    var_ulica = ulica_var,
                    key_joiner = key_joiner,
                    method = method,
                    max_Dist = max_Dist,
                    string_param = string_param)
  log_print("Similarity join - done")
  # browser()
  
  
  third_operation_res <- 
    alahomora(data1 = second_operation_res[["rest_df1"]], 
              data2 = second_operation_res[["rest_df2"]], 
              street_data = var_sim, 
              numer_var = numer_var,
              ulica_var = ulica_var,
              key_joiner = key_joiner)
  log_print("Number magic join - done")
  # browser()
  res_list <- 
    list(
    merged_data = dplyr::bind_rows(first_operation_res[["ready_df"]], second_operation_res[["ready_df"]], third_operation_res[["ready_df"]]),
    non_merged_data1 = third_operation_res[["rest_df1"]],
    non_merged_data2 = third_operation_res[["rest_df2"]]
  )
  log_print("Results are merged")
  res_list
  
  # here should be joining based on repeated assign address
}
# q - dla qgram, jaccard cousine = 1
# p "jw" 0<=p<=0,25 = 0
similarity_join <- function(data_target,
                            data, 
                            var_sim,
                            var_numer,
                            var_ulica,
                            key_joiner,
                            method,
                            max_Dist,
                            string_param) {
  
  unique_street <- unique(data_target[[var_sim]])
  arg_funcion <- 
    list(data[[var_sim]], unique_street, method, max_Dist, string_param)
  arg_funcion <- 
    setNames(arg_funcion, 
             c("x", "table", "method", "maxDist",
               ifelse(method == "jw", "p", "q")))
  similar_street<- 
    do.call("amatch", arg_funcion)
 
 temp_data <- 
   data |>
   mutate(ulica_sim = unique_street[similar_street]) |>
   filter(.data[[var_sim]] != ulica_sim) # jeżeli ta sama nazwa ulicy to brak połączenia wynika z numeru porządkowego
 temp_data[[key_joiner]] <- 
   paste(temp_data[["ulica_sim"]] , temp_data[[var_numer]], sep = "")
 temp_data[["ulica_sim"]] <- NULL
 
 
 res_df <- 
   inner_join(data_target, 
              temp_data |> select(!all_of(c(var_numer, var_ulica, "ulica_mod"))) , 
              key_joiner, relationship = "many-to-many")
 
 rest_data1 <- 
   subset(data_target, !data_target[[key_joiner]] %in% res_df[[key_joiner]])
 rest_data2 <- 
   subset(data, !data[[key_joiner]] %in% res_df[[key_joiner]])
 
 list(ready_df = res_df,
      rest_df1 = rest_data1,
      rest_df2 = rest_data2)
}





alahomora <- function(data1, 
                      data2, 
                      street_data, 
                      numer_var,
                      ulica_var,
                      key_joiner) {
  # browser()
  first_part <- 
    number_remover_join(data1_rem = data2, 
                        data2_target = data1, 
                        street_data = street_data, 
                        numer_data = numer_var, 
                        ulica_var = ulica_var,
                        key_joiner= key_joiner) 
  remain_data1 <- 
    subset(data1, !data1[[key_joiner]] %in% first_part[["res_df"]][[key_joiner]])
  # browser()
  second_part <- 
    number_remover_join(data1_rem = remain_data1, 
                        data2_target = first_part[["miss_df"]], 
                        street_data = street_data, 
                        numer_data = numer_var,
                        ulica_var = ulica_var,
                        key_joiner = key_joiner)
  

  
  merged_data <- 
    dplyr::bind_rows(first_part[["res_df"]], second_part[["res_df"]])
  remain_data2 <- 
    subset(first_part[["miss_df"]], !first_part[["miss_df"]][[key_joiner]] %in% second_part[["res_df"]][[key_joiner]])
  
  # browser()
  list(ready_df = merged_data,
       rest_df1 = second_part[["miss_df"]],
       rest_df2 = remain_data2)
}

number_remover_join <- function(data1_rem, data2_target, 
                                street_data, numer_data, ulica_var, key_joiner) {
  # browser()
  final_data <- data.frame()
  keeper_row <- numeric()
  
  data1_rem[["temp_key"]] <- 
    str_remove_all(paste(str_to_lower(data1_rem[[street_data]]), str_extract(data1_rem[[numer_data]], "\\d+")), " ")
  ind_flag <- 
    data1_rem[["temp_key"]] %in% data2_target[[key_joiner]]
  
  part_to_join <- 
    data1_rem[ind_flag, ]
  part_to_join[[key_joiner]] <- 
    part_to_join[["temp_key"]] 
  part_to_join[["temp_key"]] <- NULL
  
  part_miss <- 
    data1_rem[!ind_flag, ]
  part_miss[["temp_key"]] <- NULL
  
  
  list(res_df = left_join(part_to_join, 
                          data2_target |> select(!all_of(c(numer_data, ulica_var, "ulica_mod"))), 
                          key_joiner,
                          relationship = "many-to-many"),
       miss_df = part_miss)
  
}



# Joining correction ------------------------------------------------------


imperio <- function(data, 
                    bdot_cols,
                    key_joiner,
                    decl_ceeb, living_ind,
                    bdot_build_type,
                    ceeb_other,
                    non_living_ind,
                    id_col,
                    ceeb_build_type, 
                    ceeb_single,
                    ceeb_multi,
                    ceeb_multi_order,
                    ceeb_single_order,
                    ceeb_other_order,
                    ceeb_nonliving_order) {
  
  living_data <-
    subset(data, data[[decl_ceeb]] %in% living_ind)
  non_living_data <-
    subset(data, !data[[decl_ceeb]] %in% living_ind)
  
  living_data[[ceeb_build_type]] <-
    ifelse(
      is.na(living_data[[ceeb_build_type]])|
        living_data[[ceeb_build_type]] %in% ceeb_other, "inny",living_data[[ceeb_build_type]])
  
  
  singlefamily <-
    special_join(data = living_data, 
                 order_type = ceeb_single_order, 
                 var_bdot = bdot_build_type, 
                 var_ceeb = ceeb_build_type, 
                 value = ceeb_single,
                 key_out = key_joiner)
  multifamily <-
    special_join(data = living_data, 
                 order_type = ceeb_multi_order, 
                 var_bdot = bdot_build_type, 
                 var_ceeb = ceeb_build_type, 
                 value = ceeb_multi,
                 key_out = key_joiner)

  other_living <-
    special_join(data = living_data, 
                 order_type = other_order, 
                 var_bdot = bdot_build_type, 
                 var_ceeb = ceeb_build_type, 
                 value = "inny",
                 key_out = key_joiner)
  
  # browser()
  nonliving <-
    ultra_special_join(data = non_living_data,
                       key_out = key_joiner,
                       order_type = ceeb_nonliving_order,
                       var_bdot = bdot_build_type)
  

  final_merged <-
    rbind(singlefamily, multifamily, other_living, nonliving)

  final_non_merged <-
    data |>
    filter(!.data[[id_col]] %in% final_merged[[id_col]])
  final_non_merged <- 
    final_non_merged[bdot_cols]

  list(merged_data = final_merged,
       non_merged_data = final_non_merged)
  
}


special_join <- function(data, order_type, var_bdot, var_ceeb, value, key_out){
  sub_data <- 
    subset(data, data[[var_ceeb]] %in% value)
  razem <- data.frame()
  
  for(i in order_type){
    if(i != "others") {
      target_data <- subset(sub_data, sub_data[[var_bdot]] == i)
    } else {
      target_data <- sub_data
    }
    sub_data <- 
      anti_join(sub_data, target_data, by = key_out)
    razem <- rbind(razem, target_data)
    if(nrow(sub_data) == 0) {
      break()
    }
  }
  razem
}


ultra_special_join <- 
  function(data, order_type, var_bdot, key_out){
  # browser()
  sub_data <- data
  razem <- data.frame()
  order_type <- 
    c("", order_type)
  
  while(length(order_type) > 0){
    order_type <- 
      order_type[-1]
    if(length(order_type) != 1) {
      target_data <- subset(sub_data, !sub_data[[var_bdot]] %in% order_type)
    } else {
      target_data <- sub_data
    }
    sub_data <- 
      anti_join(sub_data, target_data, by = key_out)
    razem <- rbind(razem, target_data)
    if(nrow(sub_data) == 0) {
      break()
    }
  }
  razem
}

# order type - first ceeb record is trying join certain type of building
# if not, than next position, if join than break loop
# possible better solution without loop: custom sort and take first position

# 
# imperio <- function(data, target_data, 
#                     decl_ceeb, living_ind,
#                     non_living_ind,
#                     key_joiner, 
#                     id_col,
#                     bdot_build_type, 
#                     ceeb_build_type, 
#                     ceeb_single,
#                     ceeb_multi,
#                     ceeb_multi_order,
#                     ceeb_single_order,
#                     ceeb_other_order,
#                     ceeb_zbior) {
#   # browser()
#   temp_data <- 
#     data[c(id_col, key_joiner)] |>
#     distinct(.data[[id_col]], .keep_all = TRUE)
#   target_data[[key_joiner]] <- NULL
#   target_data <- 
#     target_data |>
#     left_join(temp_data, by = id_col)
#   
#   living_data <-
#     subset(data, data[[decl_ceeb]] %in% living_ind)
#   non_living_data <-
#     subset(data, !data[[decl_ceeb]] %in% living_ind)
#   living_data[[ceeb_build_type]] <-
#     ifelse(
#       is.na(living_data[[ceeb_build_type]])|
#         living_data[[ceeb_build_type]] %in% ceeb_other, "inny",living_data[[ceeb_build_type]])
#   # browser()
#   jednorodzinne <-
#     special_join(data = living_data,
#                  bdot_data = target_data,
#                  key_join = key_joiner,
#                  order_type = ceeb_single_order,
#                  var_bdot = bdot_build_type,
#                  var_ceeb = ceeb_build_type,
#                  value = ceeb_single)
#   
#   wielorodzinne <-
#     special_join(data = living_data,
#                  bdot_data = target_data,
#                  key_join = key_joiner,
#                  order_type = ceeb_multi_order,
#                  var_bdot = bdot_build_type,
#                  var_ceeb = ceeb_build_type,
#                  value = ceeb_multi)
#   
#   
#   inne_mieszkalne <-
#     special_join(data = living_data,
#                  bdot_data = target_data,
#                  key_join = key_joiner,
#                  order_type = other_order,
#                  var_bdot = bdot_build_type,
#                  var_ceeb = ceeb_build_type,
#                  value = "inny")
#   
#   
#   
#   publiczne_type <-
#     unique(target_data[[bdot_build_type]])
#   publiczne_type <-
#     publiczne_type[!publiczne_type %in% ceeb_multi_order]
#   
#   niemieszkalne <-
#     special_join(data = non_living_data,
#                  bdot_data = target_data,
#                  key_join = key_joiner,
#                  order_type = c(publiczne_type, ceeb_zbior, "others"),
#                  var_bdot = bdot_build_type,
#                  var_ceeb = decl_ceeb,
#                  value = non_living_ind)
#   
#   
#   # browser()
#   final_merged <-
#     rbind(jednorodzinne, wielorodzinne, niemieszkalne, inne_mieszkalne)
#   
#   final_non_merged <-
#     target_data |>
#     filter(!.data[[id_col]] %in% final_merged[[id_col]])
#   
#   list(merged_data = final_merged,
#        non_merged_data = final_non_merged)
#   
# }


# 
# special_join <- function(data, bdot_data, key_join, order_type, var_bdot, var_ceeb, value){
#   # browser()
#   sub_data <- subset(data, data[[var_ceeb]] %in% value)
#   razem <- data.frame()
#   
#   for(i in order_type){
#     if(i != "others") {
#       temp_bdot <- subset(bdot_data, bdot_data[[var_bdot]] == i)
#       bdot_data <- subset(bdot_data, bdot_data[[var_bdot]] != i)
#     } else {
#       temp_bdot <- bdot_data
#     }
#     temp_ceeb <- inner_join(sub_data, temp_bdot, by = key_join)
#     sub_data <- anti_join(sub_data, temp_bdot, by = key_join)
#     razem <- rbind(razem, temp_ceeb)
#     if(nrow(sub_data) == 0) {
#       break()
#     }
#   }
#   razem
# }

