# 0015 — Numery i stan magazynowy części

## Decyzja

Katalog firmy przechowuje dziesięciocyfrowy, generowany numer magazynowy oraz
liczbę sztuk. Numer jest globalnie unikalny, niezmienny i służy do etykiet QR.
Wewnętrzny UUID pozostaje identyfikatorem rekordów. Starsze etykiety UUID
nadal otwierają część. Ilość magazynowa jest niezależna od ilości w projektach.

Zmiany stanu wykonuje administrator firmy. Każda zmiana zapisuje poprzedni
i nowy stan, różnicę, autora oraz identyfikator żądania. Blokada transakcyjna
zapobiega utracie równoczesnych zmian. Ponowienie tego samego żądania
nie zmienia stanu ponownie. Stan nie może być ujemny. Odczyty i zapisy
wymagają aktywnej firmy.

## Wdrożenie

Migracje 0003–0005 dodają pola, przypisują numery istniejącym częściom
i ustanawiają unikalność oraz historię zmian. Stan początkowy wynosi zero.
Administrator wprowadza rzeczywisty stan po sprawdzeniu fizycznej ilości.

Przed migracją zweryfikować kopię bazy i plików. Zbudować obrazy, zatrzymać
backend na czas migracji, wykonać migracje jednorazowo i uruchomić nowy
backend oraz frontend. Sprawdzić stan usług i odczyt części. Po zapisaniu
ruchów wycofanie migracji usuwa dane magazynowe, dlatego awarie naprawiać
kolejnym wydaniem lub odtwarzać zweryfikowaną kopię w ramach procedury odzyskiwania.
