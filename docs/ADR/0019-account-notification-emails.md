# 0019 — Powiadomienia o koncie

Wiadomości o utworzeniu konta, zaproszeniu, potwierdzeniu adresu, ustawieniu
hasła tymczasowego, blokadzie i usunięciu
korzystają ze wspólnego szablonu HTML oraz wersji tekstowej. Treść jest
renderowana po stronie serwera. Dane wejściowe w HTML podlegają escapowaniu.
Wiadomości z działaniem zawierają przycisk i widoczny link zapasowy.

Administracja kont platformy wysyła hasło tymczasowe na aktualny adres konta
z linkiem do logowania. Błąd wysyłki wycofuje zmianę hasła. Hasło jest
przechowywane jako hash i nie trafia do audytu ani odpowiedzi API.
Przyjęcie wiadomości przez SMTP nie gwarantuje dostarczenia do skrzynki.

Blokada konta obowiązuje również przy awarii SMTP. W takim przypadku panel
informuje administratora o nieudanej wysyłce. Ponowne zapisanie już
zablokowanego konta nie wysyła kolejnego powiadomienia. Trwałe usunięcie również
pozostaje skuteczne przy awarii SMTP i wyświetla ostrzeżenie w panelu. Zmiana hasła wymaga
aktywnego konta.

Wysyłka jest synchroniczna w transakcji. Awaria zatwierdzania po przyjęciu
wiadomości przez SMTP może spowodować rozbieżność. Hasło w skrzynce odbiorcy
pozostaje wrażliwą informacją do czasu jego zmiany.
