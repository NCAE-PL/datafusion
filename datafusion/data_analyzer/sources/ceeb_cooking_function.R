log_print("Starting joining ceeb's raports")

# do zmiany count bazuje na argumencie nie hardcoding
# condtion czy ma sens gdzieś sens

#' @description
#' Make some basic cleaning in ceeb data. Some operation for klasy, other for urzadzania.
#' 
#' @param data data.frame, klasy or urzadzenia data
#' @param klasy TRUE or FALSE, indicator for type of input data
#' @param miss_var_filter char vector, refer to column's name filter missing values
#' @param ceeb_div TRUE or FALSE, indicator for naming divergence between urzadzenai i klasy

ceeb_cleaner <- function(data, 
                         numer_addr, street_addr,
                         new_numer_addr, new_street_addr,
                         na_filter_col,
                         log_file = c(TRUE, FALSE)) {
  # browser()
  colnames(data) <- str_replace_all(colnames(data), pattern = " ", replacement = "_")
  
  # if big df than better solution is iteration by for not pmap
  colnames(data)[which(colnames(data) == numer_addr)] <- new_numer_addr
  colnames(data)[which(colnames(data) == street_addr)] <- new_street_addr
  
  temp_x <- data[na_filter_col]
  temp_x <- map(temp_x, is.na)
  row_ind <- unlist(pmap(temp_x, .f = sum)) == 0
  
  data <- data[row_ind,]
  # browser()
  if(log_file) {
   log_print(paste("Number of deleted rows due missing data is:", sum(!row_ind)))
  }
  
  data
}


klasy_df_creatior <- function(data, summary_var, divice_class) {
  
  res_df <- 
    data[summary_var]
  # browser()
  res_df <- 
    res_df |> 
    na.omit() |>
    count(!!!rlang::data_syms(summary_var)) |>
    pivot_wider(names_from = all_of(divice_class), values_from = "n", values_fill = 0)
}


#' @description
#' Joining urzadzenia and klasy data.frame based on set of columns and if condition is met
#' @param urzadzenia data.frame which contain information about urzadzanie
#' @param klasy data.frame which contain information about klasy
#' @param by_cols char vector, join columns 
#' @param kociol_filter char vector, values condition in col_kociol
#' @param col_kociol char vector, column condtion

# dodać zamianę ulica i numer budynku na nazwy bdot

merge_ceebs_raports <- 
  function(urzadzenia, klasy, by_cols, kociol_filter, col_kociol) {
    
    impute_zero_cols <- 
      colnames(klasy)[!colnames(klasy) %in% by_cols]

    res_df <- 
      dplyr::bind_rows(
        subset(urzadzenia, !urzadzenia[[col_kociol]] %in%  kociol_filter),
        subset(urzadzenia, urzadzenia[[col_kociol]] %in%  kociol_filter) |>
          left_join(klasy, by = by_cols)
        )
    # browser()
    res_df[impute_zero_cols][is.na(res_df[impute_zero_cols])] <- 0
    res_df
  }

impute_nmb_divice <- function(data, nmb_divice, using_device, higher_var) {
  
  data[[nmb_divice]] <- 
    as.numeric(data[[nmb_divice]])
  data[[using_device]] <- 
    as.numeric(data[[using_device]])
  
  data[[using_device]] <- 
    ifelse(is.na(data[[using_device]]), data[[nmb_divice]], data[[using_device]])
  data[[nmb_divice]] <- 
    ifelse(is.na(data[[nmb_divice]]), data[[using_device]], data[[nmb_divice]])
  
  lower_var <- 
    c(nmb_divice, using_device)
  lower_var <- 
    lower_var[lower_var != higher_var]
  
  data[[lower_var]] <- 
    ifelse(data[[lower_var]] > data[[higher_var]], 
           data[[higher_var]], data[[lower_var]])
  data
  
}





