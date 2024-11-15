# Config loader -----------------------------------------------------------
log_print("Starting loading and validate config parameters")

config_to_env <- function(file_name) {
  
  yaml_file <- suppressWarnings(yaml::read_yaml(file_name))
  params <- unlist(map(.x = yaml_file, .f = names))
  group_names <- str_remove_all(names(params), "\\d+")
  params <- unname(params)
  invisible(map2(params, group_names, .f = extract_param))
}

extract_param <- function(param, group_name) {
  temp_value <- config::get(value = param, config = group_name)
  assign(param, temp_value, envir = globalenv())
}

# Loading params ----------------------------------------------------------




# Params_validator --------------------------------------------------------


yml_validator <- function() {
  # browser()
  i <- 0
  tryCatch(
    error = function(cnd) {
      log_print("h3_resolution have to be integer beetwen 5 and 10")
      i <<- i + 1
      },
    stopifnot(h3_resolution > 5 & h3_resolution < 10)
  )
  tryCatch(
    error = function(cnd) {
      log_print("gini_in_topsis need to be logical value")
      i <<- i + 1
    },
    stopifnot(is.logical(gini_in_topsis))
  )
  tryCatch(
    error = function(cnd) {
      log_print("gini_lorenz need to be logical value")
      i <<- i + 1
    },
    stopifnot(is.logical(gini_lorenz))
  )
  tryCatch(
    error = function(cnd) {
      log_print("gini_method must be trapz or aprox")
      i <<- i + 1
    },
    stopifnot(gini_method %in% c("trapz", "aprox"))
  )
  tryCatch(
    error = function(cnd) {
      log_print("classification_method must be average, volatility, distance or topsis")
      i <<- i + 1
    },
    stopifnot(classification_method %in% c("average", "volatility", "distance", "topsis"))
  )
  tryCatch(
    error = function(cnd) {
      log_print("complex_distance have to be number greater than 1")
      i <<- i + 1
    },
    stopifnot(complex_distance > 1)
  )
  tryCatch(
    error = function(cnd) {
      log_print("string_max_distance have to be number beetwen 0 and 1")
      i <<- i + 1
    },
    stopifnot(string_max_distance > 0 & string_max_distance < 1)
  )
  tryCatch(
    error = function(cnd) {
      log_print("string_method have to be osa, lv, dl, hamming, lcs, qgram, cosine, jaccard, jw or soundex")
      i <<- i + 1
    },
    stopifnot(string_method %in% c("sa", "lv", "dl", "hamming", "lcs", "qgram", "cosine", "jaccard", "jw", "sounde"))
  )
  tryCatch(
    error = function(cnd) {
      log_print("string_max_distance have to be number beetwen 0 and 1")
      i <<- i + 1
    },
    stopifnot(ifelse(string_method == "jw" & string_max_distance <= 0 & 
                       string_max_distance >= 0.25, FALSE, TRUE))
  )
  tryCatch(
    error = function(cnd) {
      log_print("heat_threshold need be between 0.25 and 0.75")
      i <<- i + 1
    },
    stopifnot(heat_threshold > 0.25 & heat_threshold < 0.75)
  )
  tryCatch(
    error = function(cnd) {
      log_print("heat_development have to be h3, none or distance")
      i <<- i + 1
    },
    stopifnot(heat_development %in% c("h3", "none", "distance"))
  )
  # stopifnot("Params in config fige  dont pass condtions. Please write correct values" = i == 0)
# i
  log_print("Config parameters are valid and loaded in evironment")
}





# Loading bdot params -----------------------------------------------------


