
log_print("Starting address cleaning procedure")

# Functions ---------------------------------------------------------------

address_flag_list <- function(data, street_name, numer_var) {
  
  ulice <- unique(data[[street_name]])
  street_with_number <- ulice[str_detect(ulice, pattern = "\\d")]
  
  addr_numb <- unique(data[[numer_var]])
  numer_with_dash <- addr_numb[str_detect(addr_numb, "[-]", negate = FALSE)]
  slasher_numer <- addr_numb[str_detect(addr_numb, "/", negate = FALSE)]
  
  list(
    street_with_number = street_with_number,
    numer_with_dash = numer_with_dash,
    slasher_numer = slasher_numer
  )
}

# search for street_var with number in set A and if that names isn't in set B
# than move that pat to numer_var and in street_var remove
clean_street_name <- function(data, street_var, numer_var, bdot_var, 
                              log_file = c(TRUE, FALSE)) {
  if(log_file) {
    log_print("Starting clean_street_name")
  }
  
  bdot_var <- str_to_lower(bdot_var)
  cond_test <- ifelse(str_detect(data[[street_var]], pattern = "^\\w(.)+\\d+$") & # korekta z ^\\w(.)+\\d
                        !str_to_lower(data[[street_var]]) %in% bdot_var, 
                      TRUE, FALSE)
  
  data[cond_test, numer_var] <-
    ifelse(is.na(data[cond_test, numer_var, drop = TRUE]),
           str_trim(str_extract(data[cond_test, numer_var],  pattern = regex("(\\s+\\d+(.)*$|\\s$)"))),
           data[cond_test, numer_var, drop = TRUE])
  data[cond_test, street_var] <-
    str_remove(data[cond_test, street_var, drop = TRUE],  pattern = regex("(\\s+\\d+(.)*$|\\s$)"))
  if(log_file) {
    log_print(paste("Modified or removed expressions after slasher:", sum(cond_test)))
  }
  
  data
  
}

### Remove from numer information about oficyna and change typ_deklaracji 
### to B
oficyna_remover <- function(data, numer_var, deklaracja) {
  data[[deklaracja]] <-
    ifelse(str_detect(str_to_lower(data[[numer_var]]), pattern = "oficyna"),
           "B", data[[deklaracja]])
  data[[numer_var]] <- 
    str_trim(gsub("oficyna.*", x = data[[numer_var]], ignore.case = TRUE, replacement = ""))
  data
}


## remove records which include rod's or other problematic cases
dzialka_remover <- function(data, numer_var, log_file = c(TRUE, FALSE)) {
  if(log_file) {
    log_print("Starting dzialka_remover")
  }
  
  to_remove <- str_detect(str_to_lower(data[[numer_var]]), pattern = "dzialka|dz|działka|rod|altanka|altana|garaż|R\\.O\\.D|-$")
  data <- data[!to_remove,]
  if(log_file) {
    log_print(paste("Number of removed records, which contains epressions related to działka:", sum(to_remove)))
  }
  data
}
### remove records, which dont have digits in numer variable
with_number <- function(data, numer_var, log_file = c(TRUE, FALSE)) {
  
  if(log_file) {
    log_print("Starting with_number case")
  }
  
  to_remove <- str_detect(data[[numer_var]], "[\\d]", negate = TRUE)
  data <- data[!to_remove,]
  if(log_file) {
    log_print(paste("Number of removed records, which don't have number in ",
                    numer_var, ": ",
                    sum(to_remove)), sep = "")
  }
  if(log_file) {
    log_print("Records with no number in adress number removed")
  }
  
  data
}

### remove from numer variable additional info
remove_add_info <- function(data, numer_var) {
  replacement_var <- gsub(x = data[[numer_var]], 
                          pattern = "lokal.*|\\s*-*\\s*front.*|lokal.*|lok.*|bud.*|paw.*|pawilon.*|", 
                          ignore.case = TRUE,
                          replacement = "")
  replacement_var <- str_trim(replacement_var)
  data[[numer_var]] <- replacement_var
  data
}
### remove paranthesis and its contents
paranthesis_remover <- function(data, numer_var) {
  data[[numer_var]] <- str_remove(data[[numer_var]], "\\(.*")
  data[[numer_var]] <- str_trim(data[[numer_var]])
  data
}


### divide records by  too many letters in numer_var
records_too_many_letter <- function(data, numer_var, log_file = c(TRUE, FALSE)) {
  
  if(log_file) {
    log_print("Starting records_too_many_letter")
  }
  
  to_remove <- str_detect(data[[numer_var]], pattern = "[a-zA-Z]{3,}")
  if(nrow(data[to_remove,]) > 100) {
    warning("There is above 100 removed records due to too many letters in number variable")
  }
  if(log_file) {
    log_print(paste("Number of deleted record, whhich containt too 3 or more letters in ",
                    numer_var, ": ",
                    sum(to_remove),
                    sep = ""))
  }
  data[!to_remove,]
}

# divide address into ulica and numer (rather no need to use with ceeb data, used for zabytki and other data from city)
divide_address <- function(data, address_var, new_street_var, new_number_var) {
  data[[new_number_var]] <-  str_extract(data[[address_var]], pattern = regex("(\\s+\\d+(.)*$|\\s$)"))
  data[[new_street_var]] <- str_extract(data[[address_var]], pattern = regex("(.)*\\w(?=\\s+\\d+(.*)?$)", ignore_case = TRUE))
  data
}



####### remove slasher and numbers after it, if it isn't present in bdot numer data
# (assumptions: it is number of flat in multifamily house or just wrong number)
# and that part of string is moved to variable "Numery_lokali_mieszkalnych_objętych_deklaracją"
# if it is empty

slasher_case <- function(data, numer_var, lokal_var, bdot_slasher, log_file = c(TRUE, FALSE)) {
  
  if(log_file) {
    log_print("Starting slasher_case")
  }
  
  
  numer_addr <- data[[numer_var]]
  state_to_modify <- 
    str_detect(numer_addr, pattern = "/") & 
    !(numer_addr %in% bdot_slasher)
  if(log_file) {
    log_print(paste("Number of modified records is:", sum(state_to_modify)))
  }
  data[[lokal_var]] <- 
    ifelse(state_to_modify & is.na(data[[lokal_var]]),
           str_extract(data[[numer_var]], pattern = "/((.)+)$", group = 1),
           data[[lokal_var]])
  data[[numer_var]] <- 
    ifelse(state_to_modify,
           str_remove(data[[numer_var]], pattern = "/(.)+$"), data[[numer_var]])
  data
  
}


# function duplicates record by occurrence of pattern in var_number
# it checks what symbol is in left and right hand than creates 
# natural ordered sequence, e.g. lef_hand = BE, righ_hand = BG,
# sequence is c(BE,BF,BG). Fucntion assumption is that only last symbol
# is changeable. Function mark some recors for review, for example pattern c(63a,b,c)
# is not detected and thus marked.
# var_number is column where value from sequance go
duplicated_by_dash <- function(data, numer_var, bdot_dash, duplication_id,
                               log_file = c(TRUE,FALSE)) {
  
  if(log_file) {
    log_print("Starting duplicated_by_dash")
  }
  
  
  state_to_modify <- 
    str_detect(data[[numer_var]], "^[^-]*-[^-]*$") & 
    !data[[numer_var]] %in% bdot_dash
  
  
  data_to_modify <- 
    data[state_to_modify,]
  data_to_keep <- 
    data[!state_to_modify,]
  rows_to_mod <- nrow(data_to_modify)
 # browser()
  if(rows_to_mod > 0) {
    
    data_to_modify <- 
      split(data_to_modify, 1:rows_to_mod)
    data_to_modify <- map(data_to_modify, safely(dash_duplicator), numer_var)
    
    out <- transpose(data_to_modify)
    state_ok <- map_lgl(out$error, is.null)
    if(sum(!state_ok) > 0 & log_file == 1){
      log_print(out$error[!state_ok])
    }
    
    repaired_data <- out$result[state_ok]
    rewizja_ceeb <-
      do.call("rbind",map(repaired_data,1)[unlist(map(repaired_data,2))])
    repaired_df <- map(repaired_data,1)[!unlist(map(repaired_data,2))]
    
    label_id <- paste("dash", as.character(1:length(data_to_modify), sep = "_"))
    
    repaired_df <- 
      map2(repaired_df, paste("dash", as.character(1:length(repaired_df), sep = "_")), 
           \(x,y) mutate(x, duplication_id =  y))
    
    repaired_df <- 
      do.call("rbind",repaired_df)
    if(log_file){
      log_print(paste("Number of observation to modified: ",
                      rows_to_mod,
                      " .Number of observation after replication: ",
                      nrow(repaired_df),
                      sep = ""))
    }
    
    if(log_file){
      log_print(paste("Number of discarded observations due to unknown pattern is: ",
                      nrow(rewizja_ceeb)))
    }
    rbind(data_to_keep, repaired_df)

    } else {
      log_print("No data has to be modified")
      data_to_keep
  }
  

  # repaired_data <- map(data_to_modify, dash_duplicator, numer_var)
  # 
  # rewizja_ceeb <- 
  #   do.call("rbind",map(repaired_data,1)[unlist(map(repaired_data,2))])
  # repaired_df <- map(repaired_data,1)[!unlist(map(repaired_data,2))]
  # 
  # label_id <- paste("dash", as.character(1:sum(unlist(map(repaired_data,2))), sep = "_"))
  # 
  # repaired_df <- 
  #   map2(repaired_df, paste("dash", as.character(1:length(repaired_df), sep = "_")), 
  #        \(x,y) mutate(x, duplication_id =  y))
  # 
  # clean_ceeb <- rbind(data_to_keep, 
  #                     do.call("rbind",repaired_df))
  # 
  # list(clean_ceeb = clean_ceeb,
  #      rewizja_ceeb = rewizja_ceeb)
  
}

dash_duplicator <- function(prob_mixed, var_number) {
  # browser()
  last_symbol <- str_sub(prob_mixed[[var_number]], start = -1, end = -1)
  dec_x <- ifelse(str_detect(last_symbol, "\\d"), "number", "letter")
  left_hand <- ifelse(dec_x == "number",
                      str_extract(prob_mixed[[var_number]], pattern = "(\\d+)-", group = 1),
                      str_extract(prob_mixed[[var_number]], pattern = "([a-zA-Z]+)-", group = 1))
  right_hand <- ifelse(dec_x == "number",
                       str_extract(prob_mixed[[var_number]], pattern = "-(\\d+)", group = 1),
                       str_extract(prob_mixed[[var_number]], pattern = "-\\d*([a-zA-Z]+)", group = 1))
  
  if(dec_x != "number") {
    base_string <- str_extract(prob_mixed[[var_number]], pattern = "\\d+")
    left_length <- str_length(left_hand)
    right_length <- str_length(right_hand)
  }
  
  if(is.na(right_hand)| (is.na(left_hand) & dec_x == "number")) {
    list(df = prob_mixed, review = TRUE)
  } else {
    if(dec_x == "number") {
      left_hand <- as.numeric(left_hand)
      right_hand <- as.numeric(right_hand)
      if(left_hand > right_hand) {
        list(df = prob_mixed, review = TRUE)
      } else {
        numer_var <- seq(from = left_hand, to = right_hand, by = 1)
        prob_mixed <- prob_mixed[replicate(length(numer_var), 1),]
        prob_mixed[[var_number]] <- numer_var
        list(df = prob_mixed, review = FALSE)
      }
      
    } else {
      if(!is.na(left_length) & left_length != right_length & left_length >= 1) {
        list(df = prob_mixed, review = TRUE)
      } else {
        if(!is.na(left_hand)) {
          left_position <- which(str_to_lower(str_sub(left_hand, start = -1, end = -1)) == letters)
          base_case <- NULL
        } else {
          left_position <- 1
          base_case <- base_string
          left_hand <- right_hand
        }
        right_position <- which(str_to_lower(str_sub(right_hand, start = -1, end = -1)) == letters)
        if(left_position > right_position) {
          list(df = prob_mixed, review = TRUE)
        } else {
          letter_var <- seq(from = left_position, to = right_position, by = 1)
          
          if(str_sub(left_hand, start = -1, end = -1) %in% LETTERS) {
            x <- paste(base_string, str_sub(left_hand,-5,-2), LETTERS[letter_var],sep = "")
          } else {
            x <- paste(base_string, str_sub(left_hand, -5,-2), letters[letter_var], sep = "")
          }
          
          x <- c(base_case, x)
          prob_mixed <- prob_mixed[replicate(length(x), 1),]
          prob_mixed[[var_number]] <- x
        }
        list(df = prob_mixed, review = FALSE)
      }
    }
  }
}


# duplicates record by coma separator. Sequance go to var_coma column.
duplicated_by_comma <- function(data, numer_var, duplication_id,
                                log_file = c(TRUE, FALSE)) {
  
  if(log_file) {
    log_print("Starting duplicated_by_comma")
  }
  
  state_to_modify <- str_detect(data[[numer_var]], ",")
  data_to_modify <- 
    data[state_to_modify,]
  data_to_keep <- 
    data[!state_to_modify,]
  rows_to_mod <- nrow(data_to_modify)
  if(rows_to_mod != 0) {
    data_to_modify <- 
      split(data_to_modify, 1:rows_to_mod)
    
    data_to_modify <- map(data_to_modify, safely(coma_duplicator), numer_var)
    out <- transpose(data_to_modify)
    state_ok <- map_lgl(out$error, is.null)
    
    data_to_modify <- out$result[state_ok]
    if(sum(!state_ok) > 0 & log_file == 1){
      log_print(out$error[!state_ok])
    }

    label_id <- paste("coma", as.character(1:length(data_to_modify), sep = "_"))
    data_to_modify <- 
      map2(data_to_modify,label_id, 
           \(x,y) mutate(x, duplication_id = y ))
    
    data_to_modify <- 
      do.call("rbind", data_to_modify)
    if(log_file){
      log_print(paste("Number of observation to modified: ",
                      rows_to_mod,
                      " .Number of observation after replication: ",
                      nrow(data_to_modify),
                      sep = ""))
    }
    
    rbind(data_to_keep, data_to_modify)
  } else {
    log_print("No data has to be modified")
    data_to_keep
  }
  

}

coma_duplicator <- function(data, numer_var){
  
  if(str_detect(data[[numer_var]], 
                pattern = regex("\\d+[a-zA-Z]+\\s*,[a-zA-Z]"), negate = FALSE)) {
    
    number_to_add <- str_extract(data[[numer_var]], pattern = regex("^\\d+"))
    new_number <- unlist(str_split(data[[numer_var]], pattern = ","))
    new_number <- 
      c(new_number[1], paste(number_to_add, new_number[-1], sep = ""))
    data <- data[replicate(length(new_number), 1),]
    data[[numer_var]] <- new_number
    data
  } else {
    new_number <- unlist(str_split(data[[numer_var]], pattern = ","))
    data <- data[replicate(length(new_number), 1),]
    data[[numer_var]] <- new_number
    data
  }
  
}

## duplicate by " i ", need generalization with coma duplicator
duplicated_by_and <- function(data, numer_var, duplication_id, 
                              log_file = c(TRUE, FALSE)) {
  if(log_file) {
    log_print("Starting duplicated_by_and")
  }
  
  # browser()
  state_to_modify <- str_detect(data[[numer_var]], " i ")
  data_to_modify <- 
    data[state_to_modify,]
  data_to_keep <- 
    data[!state_to_modify,]
  rows_to_mod <- nrow(data_to_modify)
  if(rows_to_mod != 0) {
    data_to_modify <- 
      split(data_to_modify, 1:rows_to_mod)
    
    data_to_modify <- map(data_to_modify, safely(and_duplicator), numer_var)
    out <- transpose(data_to_modify)
    state_ok <- map_lgl(out$error, is.null)
    
    data_to_modify <- out$result[state_ok]
    if(sum(!state_ok) > 0 & log_file){
      log_print(out$error[!state_ok])
    }
  
    
    label_id <- paste("and", as.character(1:length(data_to_modify), sep = "_"))
    data_to_modify <- 
      map2(data_to_modify,label_id, 
           \(x,y) mutate(x, duplication_id = y ))
    data_to_modify <- 
      do.call("rbind", data_to_modify)
    if(log_file){
      log_print(paste("Number of observation to modified: ",
                rows_to_mod,
                "\n",
                "Number of observation after replication: ",
                nrow(data_to_modify),
                sep = ""))
    }
    def_rs <- rbind(data_to_keep, data_to_modify)
    log_print("Replication by 'i' - done")
    def_rs
  } else {
    log_print("No data has to be modified in duplication by 'i' procedure")
    data_to_keep
    
  }
}


# warunek 
# sum(str_detect(new_number, "\\d+")) == 0
# wydaje się bez sensu
and_duplicator <- function(data, numer_var){
  new_number <- unlist(str_split(data[[numer_var]], pattern = " i "))
  data <- data[replicate(length(new_number), 1),]
  if(!(sum(str_detect(new_number, "\\d+")) == 0 |
       sum(str_detect(new_number, "\\d+")) == length(new_number))) {
    kk <- str_extract(new_number[1], "\\d+")
    new_number[-1] <- paste(kk, new_number[-1], sep = "")
  }
  data[[numer_var]] <- new_number
  data
  
}

### modification of liczba mieszkan
mieszkania_modification <- function(data, 
                                    duplication_id,
                                    BorA, 
                                    var_div2, 
                                    var_div1,
                                    living_indicator) {
  state_to_modify <- !is.na(data[[duplication_id]]) & data[[BorA]] == living_indicator
  data_to_modify <- data[state_to_modify,]
  data_to_keep <- data[!state_to_modify,]
  
  divider <- as.data.frame(table(data_to_modify[[duplication_id]]))
  colnames(divider)[1] <- duplication_id
  
  data_to_modify <- 
    data_to_modify |> 
    left_join(divider, by = duplication_id)

  data_to_modify[[var_div2]] <- 
    floor(data_to_modify[[var_div2]]/data_to_modify[["Freq"]])
  data_to_modify[[var_div1]] <- 
    floor(data_to_modify[[var_div1]]/data_to_modify[["Freq"]])
  data_to_modify[[var_div2]] <- 
    ifelse(data_to_modify[[var_div2]] == 0 & !is.na(data_to_modify[[var_div2]]),
           1, data_to_modify[[var_div2]])
  data_to_modify[[var_div1]] <- 
    ifelse(data_to_modify[[var_div1]] == 0 & !is.na(data_to_modify[[var_div1]]),
           1, data_to_modify[[var_div1]])
  data_to_modify[["Freq"]] <- NULL
  
  rbind(data_to_keep,data_to_modify)
  
}


# remove abbreviation (two steps, because one step is problematic)
remove_abb <- function(data, street_var) {
  data[[street_var]] <- 
    gsub(pattern = "^ul\\.|^pl\\.|^os\\.|^ulica", replacement = "", data[[street_var]],
         ignore.case = TRUE)
  data[[street_var]] <- 
    gsub(pattern = "^\\s", replacement = "", data[[street_var]],
         ignore.case = TRUE)
  data
  
}
