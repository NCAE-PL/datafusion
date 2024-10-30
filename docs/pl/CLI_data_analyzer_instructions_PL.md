
# Instrukcja uruchamiania modułu DataAnalyzer przez CLI

## Wprowadzenie

Moduł można uruchomić za pomocą interfejsu wiersza poleceń (CLI), co umożliwia użytkownikom łatwe wykonywanie analizy danych bez potrzeby ingerencji w kod źródłowy. Wystarczy użyć odpowiednich poleceń oraz przygotować plik konfiguracyjny.

## Krok 1: Przygotowanie pliku konfiguracyjnego

Plik konfiguracyjny powinien być zapisany w formacie YAML (np. `config.yml`) i zawierać kluczowe ustawienia dla analizy danych. Poniżej znajduje się przykładowa struktura pliku konfiguracyjnego:

```yaml
data_analyzer:
  terc: "12345678"  # Unikalny identyfikator dla zestawu danych
```

### Opis pól w pliku konfiguracyjnym:

- **terc**: Unikalny identyfikator, który jest wykorzystywany do filtracji danych z bazy. Powinien być zgodny z wartościami w tabelach bazy danych.


## Krok 3: Uruchomienie modułu

Aby uruchomić moduł, otwórz terminal i przejdź do katalogu, w którym znajduje się Twój skrypt. Następnie użyj następującego polecenia:

```bash
data_analyzer --config path/to/config.yml
```

### Przykład:

```bash
data_analyzer --config config.yml
```

W powyższym poleceniu:


- `path/to/config.yml`: Ścieżka do pliku konfiguracyjnego, który przygotowałeś w kroku 1.

## Krok 4: Monitorowanie wyników

Podczas uruchamiania modułu, system logowania zapisze informacje o przebiegu analizy. Możesz monitorować terminal, aby zobaczyć, czy proces zakończył się pomyślnie oraz czy wyniki zostały zapisane w bazie danych.

## Podsumowanie

Uruchamianie modułu przez CLI jest prostym i efektywnym sposobem na przeprowadzanie analizy danych. Upewnij się, że masz wszystkie potrzebne pliki i poprawnie skonfigurowany plik YAML, aby uniknąć błędów w trakcie działania.



