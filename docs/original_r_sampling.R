library(tidyverse)
library(sampling)


# Original sampling implementation used in production before the 
# development of Python package.
# it contains original idea of sampling, which can be not be 
# implemented in python due to lack of cube method in that language
# stratification based on rodzaj budynku and multiwaystratification
# on co_source+(optional) heat_connected by cube method
# balanced are also longitude and latitude variables


# required objects or names
# operat - data frame with contains population from which will be sampled.
# Coolnames: Rodzaj_budynku, centralne, heat_connected, weight (from merge ceeb and bdot), 
# pow_uzytkowa_m2, pow_obrysu_m2, inwentaryzacja, status,longitude_centroid, latitude_centroid


operat <- 
  operat %>%
  filter(!(status == "non_join"|inwentaryzacja == "nie"|is.na(centralne))) %>%
  mutate(pow_uzytkowa_m2 = ifelse(is.na(pow_uzytkowa_m2), pow_obrysu_m2, pow_uzytkowa_m2))
operat$pow_uzytkowa_m2  <- 
  ifelse(operat$pow_uzytkowa_m2 == 0, operat$pow_obrysu_m2, operat$pow_uzytkowa_m2)

operat$strata <- 
  paste(operat$Rodzaj_budynku, 
        operat$centralne, 
        operat$heat_connected)

to_sampling <- operat

# Multiway stratification -------------------------------------------------

to_sampling$latent_area <- 
  ifelse(is.na(to_sampling$weight), 
         to_sampling$pow_uzytkowa_m2, 
         to_sampling$pow_uzytkowa_m2 * to_sampling$weight)



# size should be beetwen 0-1, size is ceilling
pps_multiway <- function(data, size, strata = NULL, multiway_strata, variable_prop) {
  
  stopifnot(all(size < 1))
  strata_data <- split(data, data[[strata]])
  multiway_strata <- map(strata_data, unite, col = "multiway", all_of(multiway_strata), remove = FALSE)
  multiway_strata <- map(multiway_strata, \(x) split(x, x[["multiway"]]))
  
  multiway_var <- map(multiway_strata, \(x) lapply(x, FUN = "[[", variable_prop))
  size <- map2(multiway_strata, size, \(x,y) map(x, \(x) ceiling(nrow(x) * y)))
  
  results <- vector(length = length(size), mode = "list")
  for(i in seq_along(size)) {
    temp_var <- multiway_var[[i]]
    temp_size <- size[[i]]
    prob_vectors <- map2(.x = temp_var, .y =  temp_size,
                         .f = inclusionprobabilities)
    prob_vectors <- unname(unlist(prob_vectors))
    results[[i]] <- prob_vectors
  }
  
  
  multiway_strata <- map(multiway_strata, \(x) do.call("rbind", x))
  multiway_strata <- do.call("rbind", multiway_strata)
  multiway_strata$prob <- unlist(results)
  multiway_strata
}


strata_multiway <- function(data, pik, strata, marginal_strata, auxilary_var, seed){
  split_data <- split(data, data[[strata]])
  indicator_sample <- vector(length = length(split_data), mode = "list")
  set.seed(seed)
  for(i in seq_along(split_data)) {
    temp_data <- split_data[[i]]
    
    multiway_formula <- reformulate(marginal_strata)
    auxilary_formula <- reformulate(c(auxilary_var,"-1"))
    
    auxilary_matrix <- 
      model.matrix(auxilary_formula, temp_data)
    multiway_matrix <- 
      model.matrix(multiway_formula, temp_data)
    multiway_matrix <- 
      sweep(multiway_matrix, MARGIN = 1, as.matrix(temp_data[pik]), `*`)
    
    balanced_matrix <- cbind(multiway_matrix, auxilary_matrix)
    
    sample_ind <- samplecube(X = balanced_matrix, 
                             pik = temp_data[[pik]], 
                             method = 1, 
                             comment = FALSE)
    indicator_sample[[i]] <- sample_ind
    
  }
  data$sample_ind <- unlist(indicator_sample)
  data
}


# 'size' order is equal alphabetical order in unique value in Rodzaj_budynku
sort(unique(to_sampling$Rodzaj_budynku))
table(to_sampling$Rodzaj_budynku)


to_sampling <- 
  pps_multiway(to_sampling, 
               strata = "Rodzaj_budynku", 
               multiway_strata = c("centralne", "heat_connected"),
               variable_prop = "latent_area", 
               size = c(0.9, 0.8,0.9,0.3,0.1))
sampled <- 
    strata_multiway(to_sampling, 
                    pik = "prob",
                    strata = "Rodzaj_budynku", 
                    marginal_strata = c("centralne", "heat_connected"), 
                    auxilary_var = c("longitude_centroid", "latitude_centroid"),
                    seed = 123)
sampled <- sampled %>% filter(sample_ind > (1-1e-6))




