
log_print("Starting connectivity evaluation")

bdot_col_output <- 
  unique(c(bdot_col_output, bdot_id, bdot_pow_uzytkow, bdot_obrys, bdot_addr_distance, 
    bdot_street_col, bdot_number_col, bdot_binary_var, bdot_geom_var,
    bdot_merge_var))
h3_name <- paste("h3_", h3_resolution, sep = "") 

prep_final_h3 <- 
  function(data_h3, data_res, bdot_data, join_h3, bdot_id, geom_var,
           coord_system, h3_resolution) {
    
    final_data <-
      data_h3 |>
      st_drop_geometry() |>
      left_join(data_res, by = join_h3)
    
    final_data <- 
      bdot_data |>
      left_join(final_data |> 
                  select(all_of(c(join_h3, "index", bdot_id, "classification"))), 
                by = "id")
    
    
    class_data <- 
      subset(final_data, !is.na(final_data$classification))
    
    missing_class <- 
      subset(final_data, is.na(final_data$classification)) |>
      select(!all_of(c(join_h3, "index", "classification")))
    
    
    h3_missing <- 
      missing_class |> 
      select(all_of(c(geom_var, bdot_id)))
    h3_missing <-  
      sf::st_as_sf(x = h3_missing, 
                   wkt = bdot_geom_var, 
                   crs = coord_system)
    h3_missing$point_in_polygon <- 
      st_centroid(h3_missing[[bdot_geom_var]]) # alternatywnie st_point_on_surface (zawsze wewnątrz geometrii)
    st_geometry(h3_missing) <- "point_in_polygon"
    h3_missing[[bdot_geom_var]] <- NULL
    h3_missing <- 
      sf::st_transform(x = h3_missing,
                       crs = "EPSG:4326",
                       allow_ballpark = FALSE,
                       check = TRUE)
    h3_missing <- 
      point_to_cell(input = h3_missing, 
                    res = h3_resolution, 
                    simple = FALSE)
    colnames(h3_missing)[2] <- h3_name
    
    
    h3_missing <- 
      h3_missing |>
      left_join(class_data |> 
                  select(all_of(c(h3_name, "index", "classification"))) |> 
                  distinct(),
                by = h3_name)
    missing_class <- 
      missing_class |> 
      left_join(h3_missing, by = bdot_id)
    
    
    razem <- 
      rbind(class_data, missing_class) 
    
    razem$h3_connectivity <- 
      ifelse(razem[[bdot_heat]] == 1| razem[["classification"]] %in% c("above average", "good"),
             TRUE, FALSE)
    razem
  }
# basic_clean -------------------------------------------------------------


simple_bdot_clean <- function(data, street, floor, pow_uzytk, pow_area) {
  data[[street]] <- 
    str_replace(data[[street]], pattern = "^al\\.", "aleja")
  data[[floor]] <- 
    ifelse(is.na(data[[floor]]), 1, data[[floor]])
  data[[pow_uzytk]] <- 
    data[[pow_area]] * data[[bdot_floors]]
  data
}

# Hexagon -----------------------------------------------------------------

add_h3 <- function(data, detail_build, exluded_build, geom_var, coord_name, h3_col,
                   resolution){
  temp_data <- 
    subset(data, !data[[detail_build]] %in% exluded_build)
  
  build_to_map <-  
    sf::st_as_sf(temp_data, wkt = geom_var, crs = coord_name)
  build_to_map$point_in_polygon <- 
    st_centroid(build_to_map[[geom_var]]) # alternatywnie st_point_on_surface (zawsze wewnątrz geometrii)
  st_geometry(build_to_map) <- "point_in_polygon"
  build_to_map <- 
    sf::st_transform(x = build_to_map,
                     crs = "EPSG:4326",
                     allow_ballpark = FALSE,
                     check = TRUE)
  point_in_polygon <- 
    build_to_map[["point_in_polygon"]]
  # browser()
  build_to_map[h3_col] <- 
    point_to_cell(input = point_in_polygon, res = resolution, simple = FALSE)
  
  build_to_map
}


prep_to_evaluation <- function(data, 
                               heat_ind, 
                               area, 
                               h3_col,
                               heat_dist,
                               gini_indicator, 
                               lorenz_gini, 
                               method_gini) {
  # browser()
  s3_summary <- 
    st_drop_geometry(data)
  s3_summary[["heat_area"]] <- 
    s3_summary[[heat_ind]]*s3_summary[[area]]
  
  
  
  if(!gini_indicator) {
    s3_summary <- 
      s3_summary |> 
      group_by(.data[[h3_col]]) |>
      summarise(powierzchnia = sum(.data[[area]], na.rm = TRUE),
                heat_area = sum(heat_area, na.rm = TRUE),
                median_heat = median(.data[[heat_dist]])) |> 
      ungroup()
  } else {
    s3_summary <- 
      s3_summary |>
      group_by(.data[[h3_col]]) |>
      summarise(powierzchnia = sum(.data[[area]], na.rm = TRUE),
                heat_area = sum(heat_area, na.rm = TRUE),
                gini = gini(.data[[area]], lorenz = FALSE),
                median_heat = median(.data[[heat_dist]])) |> 
      ungroup()
    
  }
  
  s3_summary <- 
    s3_summary |>
    mutate(median_heat = ifelse(median_heat < 1, 1, median_heat), # remove case zero in denominator
           connectivity = ifelse(heat_area/powierzchnia > 0.5, TRUE, FALSE),
           alternative_connectivity = powierzchnia/median_heat)
  
  connected_h3 <-
    s3_summary |>
    filter(connectivity == 1) %>%
    .[[h3_col]]
  
  
  s3_summary$denominator <-  find_denominator(s3_summary[[h3_col]], connected_h3)
  s3_summary$heat_connectivity <- s3_summary$powierzchnia/(s3_summary$denominator+1)
  s3_summary$neighboor <- find_median_disc(s3_summary, 1, h3_col, "heat_connectivity")
  
  if(gini_indicator) {
    s3_summary <-
      s3_summary[c(h3_col, "gini", "heat_connectivity", "neighboor", "alternative_connectivity")]
  } else {
    s3_summary <-
      s3_summary[c(h3_col, "heat_connectivity", "neighboor", "alternative_connectivity")]
    
  }
  
  s3_summary <-
    s3_summary[c(h3_col, "heat_connectivity", "neighboor", "alternative_connectivity")]
  s3_summary
  
}

# discrete and equal probability for aprox
# x need be positive
# if lorenz than method can be null

gini <- function(x, lorenz = FALSE, method = c("trapz", "aprox")) {
  stopifnot(is.numeric(x))
  stopifnot(all(!is.na(x)))
  stopifnot(is.logical(lorenz))
  stopifnot(all(x >= 0))
  stopifnot((method %in% c("trapz", "aprox") & length(method) == 1)|lorenz == FALSE)
  
  if(lorenz == 0) {
    denominator <- 
      2*length(x)^2*mean(x)
    numerator <- 0
    for(i in seq_along(x)) {
      for(j in seq_along(x)) {
        temp <- abs(x[i] - x[j])
        numerator <- numerator + temp
      }
    }
    numerator/denominator
  } else {
    n <- length(x)
    x <- sort(x)
    Sn <- mean(x)
    F_x <- c(0,seq_along(x)/n)
    Si <- 0
    L_y <- c(0,rep(NA_real_, n))
    for(i in seq_along(x)) {
      Si <- Si + x[i]
      L_y[i+1] <- (Si/n)/Sn
    }
    if(method == "trapz") {
      auc <- pracma::trapz(F_x,L_y)
    } else {
      auc <- integrate(approxfun(F_x, L_y), lower = 0, upper = 1)$value
    }
    1-2*auc
    
  }
  
}

# var_stymulanta - variable where more is better
# var_destymulanta - variable where more is worse
# all variable will be transformed into stymulanta
# now var_destymulanta only work for uniform variable (for other it should 1/x)

miernik_syntetyczny <- 
  function(data, var_stymulanta, var_destymulanta = NULL,
           method = c("average", "volatility", "distance", "topsis"), 
           classification = c(TRUE, FALSE)) {
    result_df <- data
    stymulanta <- data[var_stymulanta]
    if(!is.null(var_destymulanta)) {
      destymulanta <- 1-data[var_destymulanta]
      df_temp <- cbind(stymulanta,destymulanta)
    } else {
      df_temp <- stymulanta
    }
    
    # df_temp <- cbind(stymulanta,destymulanta)
    df_record <- nrow(df_temp)
    
    if(method == "average") {
      index_var <- scale(df_temp)
      index_var <- apply(index_var, MARGIN = 1, mean)
    } else if(method == "volatility") {
      Vk <- apply(df_temp, MARGIN = 2, mean)/apply(df_temp, MARGIN = 2, sd)
      Vk <- Vk/sum(Vk)
      df_temp <- scale(df_temp)
      index_var <- as.matrix(df_temp) %*% as.matrix(Vk, ncol = 1)
      index_var <- as.numeric(index_var)
    } else if(method == "distance") {
      index_var <- numeric(df_record)
      df_temp <- scale(df_temp)
      df_temp <- rbind(df_temp, apply(df_temp, MARGIN = 2, max))
      for(i in 1:df_record) {
        index_var[i] <- as.numeric(dist(df_temp[c(i,df_record+1),]))
      }
      index_var <- 1-(index_var/mean(index_var+2*sd(index_var))) # better scaling
    } else {
      wzorzec <- numeric(df_record)
      antywzorzec <- numeric(df_record)
      index_var <- numeric(df_record)
      den_norm <- apply(df_temp, MARGIN = 2, square_sum)
      for(i in 1:ncol(df_temp)) {
        df_temp[,i] <- df_temp[,i]/den_norm[i]
        
      }
      df_temp <- rbind(df_temp, apply(df_temp, MARGIN = 2, max))
      df_temp <- rbind(df_temp, apply(df_temp, MARGIN = 2, min))
      for(i in 1:df_record) {
        wzorzec[i] <- as.numeric(dist(df_temp[c(i,df_record+1),]))
        antywzorzec[i] <- as.numeric(dist(df_temp[c(i,df_record+2),]))
        index_var[i] <- 
          antywzorzec[i]/(wzorzec[i]+antywzorzec[i] )
      }
    }
    
    
    if(classification) {
      sd_index <- sd(index_var)
      mean_index <- mean(index_var)
      result_df$index <- index_var
      result_df$classification <- 
        ifelse(index_var <= mean_index-sd_index,
               "bad",
               ifelse(index_var <= mean_index,
                      "below average",
                      ifelse(index_var < mean_index+sd_index,
                             "above average", "good")))
      result_df
    } else {
      result_df$index <- index_var
      result_df
    }
    
    
  }

# denominator for discrete connectivity

find_denominator <- function(data_x, data_y) {
 # browser()
  kk <- numeric(length(data_x))
  jj <- numeric(length(data_y))
  for(i in seq_along(data_x)) {
    for(j in seq_along(data_y)) {
      jj[j] <- grid_distance(data_x[i], data_y[j])
    }
    kk[i] <- min(jj)
  }
  kk
}

# median value of connectivity in ring of size = size

find_median_disc<- function(data_x, size, hex_var, median_var) {
  hex_disc <- get_disk(h3_address = data_x[[hex_var]], ring_size = size)
  nm <- nrow(data_x)
  neighboor <- numeric(nm)
  for(i in 1:nm) {
    temp <- hex_disc[[i]]
    temp_var <- data_x[[median_var]]
    position <- which(data_x[[hex_var]] %in% temp)
    neighboor[i] <- median(temp_var[position])
  }
  neighboor
}

# little help function used in apply
square_sum <- function(x) {
  sqrt(sum(x^2))
}



# Merging shapes ----------------------------------------------------------


# znalezienie typu budynku adresowego
# wynik lista: [1] budynki tego samego typu co adresowy [2] budynku innego typu co adresowy
find_addr_type <- function(data, var, addr_distance) {
  row_addr_build <- which(data[[addr_distance]] == min(data[[addr_distance]]))
  row_addr_build <- row_addr_build[1] # wektorowość R-a, dwa budynki mogą mieć tą samą odległość
  inclusion_value <- data[row_addr_build,var,drop = TRUE]
  list(
    same_type = subset(data, data[[var]] == inclusion_value),
    diff_type = subset(data, data[[var]] != inclusion_value)
  )
}


# podział danych lista: 
# [1] do łączenia z ceeb 
#   [a] jeden budynek na adres - dane nie wymagają żadnych działań
#   [b] wiele budynków na adres- wymagają parsowania
# [2] nie-łączenia z ceeb
conditional_split_building <- 
  function(data, cond1, living, geom, id, addr_distance) {
    stopifnot(is.data.frame(data))
    stopifnot(is.character(addr_distance))
    stopifnot(is.character(cond1))
    # stopifnot(is.character(ulica))
    # stopifnot(is.character(numer))
    stopifnot(is.character(living))
    stopifnot(is.character(geom))
    
    # data$bdot_key <- 
    #   paste(data[[ulica]], data[[numer]], sep = "_")
    data$n <- 1
    
    one_to_rule <- 
      data |> count(bdot_key) |> filter(n == 1)
    ready_data <- 
      data |> semi_join(one_to_rule, by = "bdot_key")
    data_modify <- 
      data |> anti_join(one_to_rule, by = "bdot_key")
    
    
    living_data <- 
      subset(data_modify, data_modify[[cond1]] %in% living)
    one_to_rule <- 
      living_data |> count(bdot_key) |> filter(n ==1)
    ready_data <- rbind(
      ready_data, 
      living_data |> semi_join(one_to_rule, by = "bdot_key")
    )
    living_data <- 
      living_data |> anti_join(one_to_rule, by = "bdot_key")
    
    
    non_living <- 
      subset(data_modify, !data_modify[[cond1]] %in% living)
    one_to_rule <- 
      non_living |> count(bdot_key) |> filter(n ==1)
    ready_data <- rbind(
      ready_data, 
      non_living |> semi_join(one_to_rule, by = "bdot_key")
    )
    non_living <- 
      non_living |> anti_join(one_to_rule, by = "bdot_key")
    
    non_living_list <- split(non_living, non_living$bdot_key)
    non_living_list <- map(non_living_list, find_addr_type, var = cond1, addr_distance = addr_distance)
    ready_non_living <- do.call("rbind", map(non_living_list,2))
    non_living_list <- map(non_living_list,1)
    
    
    ready_non_living$status <- "non_join"
    living_data$status <- "to_join"
    ready_data$status <- "to_join"
    ready_data <- rbind(ready_data, ready_non_living)
    ready_data$merged_id <- ready_data[[id]]
    
    list_data <- 
      list(
        ready_data = ready_data,
        non_living = do.call("rbind", non_living_list),
        living = living_data
      )
    
  }


# łączenie rekordów
merge_building <- 
  function(data, 
           merge_var, distance, id, geom, bdot_key,
           aggr_var, addr_var, bin_var, 
           addr_distance,
           living = c(TRUE, FALSE),
           complex_distance = 5,
           log_file = c(TRUE, FALSE)) {
    # browser()
    data$functional_split <- 
      paste(data[[bdot_key]], data[[merge_var]], sep = "_")
    split_data <- split(data, data$functional_split)
    
    cond_check <- unlist(map(split_data, nrow)) == 1
    data_to_merge <- split_data[!cond_check]
    
    ready_data <- split_data[cond_check]
    ready_data <- do.call("rbind", ready_data)
    ready_data$merged_id <- ready_data[[id]]
    ready_data$functional_split <- NULL
    # ready_data$bdot_key <- NULL
    if(!living) {
      ready_data$status <- "to_join"
    }
    # browser()
    if(living) {
      split_merged <-
        map(data_to_merge, merge_geom_data,
            geom,
            aggr_var, addr_var, id, bin_var, addr_distance)
    } else {
      split_merged <- 
        map(data_to_merge, create_complex_building,
            complex_distance, geom,id)
      non_complex_data <- 
        map(split_merged, 2)
      complex_data <- 
        map(split_merged, 1)
      
      complex_data <-
        map(complex_data, merge_geom_data,
            geom,
            aggr_var, addr_var, id, bin_var,addr_distance)
      split_merged <- 
        c(complex_data, non_complex_data)
    }
    # browser()
    temp_df <- do.call("rbind", split_merged)
    if(log_file) {
      log_print(paste("Number of merged shapes is: ", nrow(temp_df), sep = ""))
    }
    
    rbind(temp_df, ready_data)
    
  }

merge_geom_data <- 
  function(data, geom, aggr_var, addr_var, id, bin_var, addr_distance) {
    row_addr_build <- which(data[[addr_distance]] == min(data[[addr_distance]]))
    row_addr_build <- row_addr_build[1]
    data_wkt <- sf::st_as_sf(data, wkt = geom, crs = "EPSG:2180")
    
    new_data <- data.frame()
    new_data[1,"merged_id"] <- paste(data[[id]], collapse = "_")
    new_data[id] <- data[row_addr_build,id]
    new_data[addr_var] <- data[row_addr_build, addr_var]
    new_data[aggr_var] <- unname(colSums(data[aggr_var]))
    for(i in bin_var) {
      new_data[[i]] <- any(data[[i]])
    }
    
    new_data$status <- "to_join"
    new_data[geom] <- st_as_text(st_union(data_wkt[[geom]]))
    new_data <- as_tibble(new_data)
    new_data
  }

create_complex_building <- function(data, dist_threshold, geom, id) {
  units(dist_threshold) <- "m"
  data_wkt <- sf::st_as_sf(data, wkt = geom, crs = "EPSG:2180")
  dist_matrix <- st_distance(data_wkt[[geom]], data_wkt[[geom]])
  diag(dist_matrix) <- 999
  
  final_rows <- c()
  cols_to_inspect <- 1:nrow(data)
  inspected_rows <- 1
  
  while(!is_empty(inspected_rows)) {
    fine_rows <- c()
    for(i in inspected_rows) {
      temp_rows <- which(dist_matrix[,inspected_rows] < dist_threshold)
      fine_rows <- unique(c(temp_rows, fine_rows))
    }
    final_rows <- c(final_rows, inspected_rows)
    cols_to_inspect <- cols_to_inspect[!cols_to_inspect %in% inspected_rows]
    inspected_rows <- cols_to_inspect[cols_to_inspect %in% fine_rows]
  }
  non_final <- 1:nrow(data)
  non_final <- non_final[!non_final %in% final_rows]
  if(is_empty(non_final)) {
    list(
      complex = data[final_rows,],
      non_complex = data.frame()
    )
  } else {
    data[non_final,"status"] <- "non_join"
    data[["functional_split"]] <- NULL
    data[non_final,"merged_id"] <- data[non_final,id]
    
    list(
      complex = data[final_rows,],
      non_complex = data[non_final,]
    )
    
  }
}


divide_inw_bdot <- function(data, divide_var, divide_values, col_to_keep, ulica, numer) {
  
  bdot_excluded <- 
    subset(data, data[[divide_var]] %in% divide_values) |>
    mutate(inwentaryzacja = "nie",
           status = "nieznany",
           n = 1,
           merged_id = id)
  bdot_included <- 
    subset(data, !data[[divide_var]] %in% divide_values)
  bdot_included <- 
    bdot_included[col_to_keep]
  
  bdot_included$bdot_key <-
    paste(bdot_included[[ulica]], bdot_included[[numer]], sep = "_")
  bdot_excluded$bdot_key <-
    paste(bdot_excluded[[ulica]], bdot_excluded[[numer]], sep = "_")
  
  list(bdot_excluded = bdot_excluded,
       bdot_included = bdot_included)
}


create_pyszny_bdot <- function(data_ready, data_living, data_nonliving, data_excluded) {
  final_merged <- 
    rbind(data_ready, data_living, data_nonliving)
  final_merged$inwentaryzacja <- "tak"
  data_excluded <- 
    data_excluded[colnames(final_merged)]
  rbind(final_merged, data_excluded)
}
