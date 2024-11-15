library(tidyverse)

#' Add together two numbers
#' 
#' @param x A number.
#' @param y A number.
#' @returns A numeric vector.
#' @examples
#' add(1, 1)
#' add(10, 1)


### zamiana na 
klasy <- readxl::read_xlsx(path_to_klasy)
urzadzenia <- readxl::read_xlsx(path_to_urzadzenia)

colnames(klasy) <- str_replace_all(colnames(klasy), pattern = " ", replacement = "_")
colnames(urzadzenia) <- str_replace_all(colnames(urzadzenia), pattern = " ", replacement = "_")

if("Numer_domu" %in% colnames(klasy)) {
  colnames(klasy)[which(colnames(klasy) == "Numer_domu")] <- "Numer_budynku"
}

urzadzenia <- 
  subset(urzadzenia, 
         !is.na(urzadzenia["Źródło_ciepła"]) & 
           !is.na(urzadzenia["Ulica"]) & 
           !is.na(urzadzenia["Numer_budynku"]))
klasy <- 
  subset(klasy, 
         !is.na(klasy["Ulica"]) & 
           !is.na(klasy["Numer_budynku"]))


klasy <- 
  klasy %>% 
  select(Typ_deklaracji, Ulica, Numer_budynku, Klasa_kotła) %>%
  na.omit() %>%
  count(Typ_deklaracji, Ulica, Numer_budynku, Klasa_kotła) %>%
  pivot_wider(names_from = "Klasa_kotła", values_from = "n")

merge_ceebs_raports <- 
  function(urzadzenia, klasy, by_cols, kociol_filter, col_kociol) {
    dplyr::bind_rows(
      subset(urzadzenia, !urzadzenia[[col_kociol]] %in%  kociol_filter),
      subset(urzadzenia, urzadzenia[[col_kociol]] %in%  kociol_filter) %>%
        left_join(klasy, by = by_cols)
    )
    
  }
razem <- 
  merge_ceebs_raports(urzadzenia = urzadzenia,
                      klasy = klasy,
                      by_cols = c("Typ_deklaracji", "Ulica", "Numer_budynku"),
                      kociol_filter = c("Kocioł na paliwo stałe (węgiel, drewno, pellet lub inny rodzaj biomasy) z ręcznym podawaniem paliwa / zasypowy", 
                                        "Kocioł na paliwo stałe (węgiel, drewno, pellet lub inny rodzaj biomasy) z automatycznym podawaniem paliwa / z podajnikiem"),
                      col_kociol = "Źródło_ciepła")

openxlsx::write.xlsx(razem, path_to_save)






