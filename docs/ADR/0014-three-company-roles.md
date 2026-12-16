# 0014 — Trzy role w firmie

## Decyzja

Firma ma trzy role członkostwa. Uprawnienia administratora platformy pozostają
oddzielne od ról firmowych.

| Rola | Uprawnienia |
|---|---|
| Administrator firmy | Ustawienia firmy, członkowie, zaproszenia, katalog, przypisania projektowe oraz tworzenie, edycja, archiwizacja i trwałe usuwanie projektów. |
| Edytor projektu | Odczyt projektów firmy i edycja zawartości przypisanych aktywnych projektów, w tym folderów, zadań, plików i pozycji projektowych. |
| Obserwator | Odczyt projektów i materiałów firmy. |

Edycja jest ograniczona do aktywnych projektów. Administrator firmy przypisuje
edytorów w widoku dostępu do projektu. Co najmniej jeden aktywny administrator
musi pozostać w firmie.

## Migracja

Dotychczasowi właściciele i administratorzy otrzymują rolę administratora firmy.
Kierownicy projektów otrzymują rolę edytora. Członkostwa projektowe pozostają
zachowane. Oczekujące zaproszenia są mapowane tak samo. Migracja rozszerza
możliwość zarządzania administratorami dla dotychczasowych administratorów firmy
i odbiera kierownikom tworzenie oraz zarządzanie cyklem życia projektów.
Przed wdrożeniem należy wykonać i zweryfikować kopię bazy oraz plików zgodnie
z procedurą operacyjną. Odwrócenie mapowania wymaga danych z kopii.
