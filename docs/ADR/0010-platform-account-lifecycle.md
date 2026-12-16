# 0010 — Zarządzanie cyklem życia kont platformy

## Decyzja

Administrator platformy zarządza globalnym stanem konta, uprawnieniami platformy,
hasłem tymczasowym i członkostwami w firmach. Administrator firmy zarządza
wyłącznie członkostwem w swojej firmie.

Wyłączenie konta blokuje logowanie, unieważnia istniejące sesje i uniemożliwia
aktywację przez wcześniejsze zaproszenia. Ponowne włączenie wymaga nowej sesji.
Usunięcie konta usuwa rekord użytkownika i jego członkostwa. Dane projektowe,
pliki oraz wartości historii cen pozostają zachowane. Powiązania z autorem
zostają wyzerowane i są wyświetlane jako usunięte konto. Zdarzenie usunięcia
zachowuje identyfikator konta i administratora wykonującego operację.

## Ograniczenia

Nie można usunąć ani wyłączyć własnego konta administratora platformy. Przed
wyłączeniem lub usunięciem jedynego aktywnego właściciela firmy należy wyznaczyć
kolejnego. Operacje są wykonywane w transakcji i wymagają uprawnień administratora
platformy. Trwałe usunięcie wymaga potwierdzenia adresem e-mail.

Migracje zmieniają powiązania autorów na opcjonalne. Wdrożenie wymaga
zweryfikowanej kopii bazy i plików zgodnie z procedurą operacyjną.

## Ochrona administratorów

Konta z uprawnieniami staff lub superuser są chronione przed trwałym usunięciem.
Próba logowania zawieszonego konta z poprawnym hasłem wyświetla informację
o nieaktywności. Błędne dane zachowują neutralny komunikat.
