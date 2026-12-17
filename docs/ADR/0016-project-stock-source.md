# 0016 — Pobranie komponentu do folderu ze stanu magazynowego

## Decyzja

Podczas dodawania pozycji folderu użytkownik wybiera „Ze stanu magazynowego”
lub „Inny”. Druga opcja zachowuje dotychczasowe zachowanie pozycji katalogowej
i nie zmienia stanu. Istniejące pozycje otrzymują źródło „Inny”.

Pobranie wymaga całkowitej liczby sztuk i uprawnienia do edycji zawartości
folderu. Serwer sprawdza firmę i dostępny stan w transakcji. Zmiana ilości
pozycji koryguje pobranie, a usunięcie pozycji z folderu zwraca sztuki.
Każda zmiana stanu zapisuje ruch magazynowy i zdarzenie audytowe. Źródło
istniejącej pozycji pozostaje niezmienne. Usunięcie całego projektu nie
przywraca fizycznie pobranych części.

## Wdrożenie

Migracja dodaje pole z domyślną wartością fałszywą. Przed migracją produkcyjną
zweryfikować kopie bazy i plików, zbudować obrazy i zatrzymać backend.
Wykonać migrację raz, uruchomić usługi i sprawdzić ich stan. Po rozpoczęciu
ewidencji pobrań nie cofać migracji bez procedury odzyskiwania.
