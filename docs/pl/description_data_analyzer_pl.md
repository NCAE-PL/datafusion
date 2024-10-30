# Opis modułu DataAnalyzer

## Wprowadzenie

Moduł ten stanowi zaawansowane narzędzie do analizy danych, łącząc w sobie potęgę języków programowania Python i R. Jego głównym celem jest przetwarzanie i analiza danych dotyczących klasyfikacji CEEB (Centralnej Ewidencji Emisyjności Budynków) oraz zarządzanie danymi dotyczącymi budynków. Moduł jest przeznaczony do użytku w kontekście analizy danych w infrastrukturze budowlanej i energetycznej.

## Główne funkcjonalności

### 1. Ustawienie logowania

Moduł rozpoczyna działanie od skonfigurowania systemu logowania. Przy pomocy funkcji `setup_logging` można monitorować przebieg analiz, co jest niezwykle przydatne podczas debugowania oraz analizy wydajności. Logowanie pozwala na rejestrowanie istotnych informacji, błędów oraz ostrzeżeń, co zwiększa transparentność działania aplikacji.

### 2. Definicja funkcji `data_analyzer_run`

Funkcja `data_analyzer_run` jest centralnym elementem modułu, odpowiedzialnym za uruchomienie całego procesu analizy danych. Przyjmuje ona jako argument `config_path`, co umożliwia elastyczne dostosowanie działania modułu do różnych scenariuszy. W tej funkcji następuje szereg kluczowych operacji:

- **Wczytywanie danych wejściowych**
- **Strukturyzacja danych wejściowych**
- **Uruchomienie środowiska i skryptów napisanych w języku R**
- **Zapisywanie wyników analizy do bazy danych**

### 3. Inicjalizacja sesji i silnika bazy danych

Aby umożliwić operacje na danych, moduł inicjalizuje sesję i silnik bazy danych. Używając funkcji `get_engine` oraz `get_session`, tworzone są połączenia z bazą danych, co otwiera drogę do późniejszego zapisywania wyników analizy. Umożliwia to bezpośrednią interakcję z bazą danych oraz wydajne przetwarzanie dużych zbiorów danych.

### 4. Ładowanie struktury danych wejściowych

Kolejnym krokiem jest ładowanie struktury danych wejściowych przy użyciu klasy `DataAnalyzerReader`. Metoda `load_input_structure_from_df` przetwarza dane wczytane z raportu CEEB. Kluczowym elementem tej metody jest to, że korzysta z danych pobranych z bazy odpowiednich zestawów danych.

- **Notka**: Funkcja `_load_buildings_report` jest jednak obecnie niezaimplementowana, co oznacza, że wymaga dalszej pracy, aby w pełni wykorzystać potencjał modułu. **DO UZUPEŁNIENIA**.

### 5. Wykonywanie obliczeń w R

Po załadowaniu i przetworzeniu danych, moduł wykorzystuje funkcję `execute_r_calculation`, aby uruchomić skrypty napisane w języku R. Proces ten obejmuje:

- **Przygotowanie środowiska R**: Funkcja `prepare_r_environment` ustawia odpowiedni katalog roboczy oraz ładuje główny skrypt R. Umożliwia to dostęp do wszystkich niezbędnych funkcji oraz danych, które będą wykorzystywane w obliczeniach.
- **Walidacja konfiguracji**: Przed wykonaniem właściwych obliczeń, moduł przeprowadza walidację konfiguracji przy użyciu funkcji `execute_r_config_validation`, co zapewnia, że wszystkie wymagane parametry są poprawne.
- **Wykonanie obliczeń**: Ostatecznie, funkcja `execute_r_function` wykonuje obliczenia, przekazując dane wejściowe zdefiniowane w strukturze `DataAnalyzerInputStructure`. Wyniki są następnie konwertowane na format `DataFrame`, co umożliwia ich dalszą obróbkę w Pythonie.

### 6. Zapisywanie wyników do bazy danych

Po zakończeniu obliczeń, wyniki analizy są zapisywane w bazie danych za pomocą funkcji `save_result_to_database`. Metoda ta pobiera wyniki analizy i zapisuje je w odpowiednich tabelach w bazie danych, zapewniając, że wszystkie wyniki są przypisane do odpowiednich identyfikatorów (`terc`). Na koniec, zmiany są zatwierdzane w bazie danych.

### 7. Interfejs CLI

Moduł oferuje także prosty interfejs wiersza poleceń (CLI) za pomocą dekoratora `@click.command()`. Umożliwia to użytkownikowi uruchamianie analizy z poziomu terminala, z podaniem opcji konfiguracyjnych za pomocą argumentów. Dzięki temu użytkownik może łatwo dostosować działanie modułu do swoich potrzeb, uruchamiając go w różnych środowiskach czy z różnymi zestawami danych.

## Podsumowanie

Moduł stanowi potężne narzędzie do analizy danych w kontekście CEEB i budownictwa, łącząc elastyczność Pythona z mocą analityczną R. Dzięki zorganizowanemu podejściu do wczytywania danych, ich przetwarzania oraz przechowywania wyników, użytkownicy mogą skutecznie realizować kompleksowe analizy i raportować wyniki w efektywny sposób. 

### Notatki

- Funkcja `_load_buildings_report` wymaga zaimplementowania, aby moduł mógł w pełni wykorzystywać dostępne dane o budynkach.
