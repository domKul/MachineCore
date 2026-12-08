# MACHINE ENGINEERING MANAGEMENT SYSTEM (MEMS)
## MASTER PROJECT SPECIFICATION — VERSION 1.2

**Typ aplikacji:** wielofirmowy system webowy do projektowania, zarządzania, wyceniania i dokumentowania maszyn przemysłowych.  
**Nazwa robocza:** Machine Engineering Management System (MEMS)  
**Język interfejsu pierwszej wersji:** polski (pl-PL)  
**Hosting:** Hostinger VPS  
**Model wdrożenia:** Docker Compose  
**Status dokumentu:** główna specyfikacja wymagań dla Codex

---

# 1. CEL I ZAKRES PROJEKTU

Celem jest stworzenie profesjonalnej aplikacji internetowej, która gromadzi w jednym miejscu informacje dotyczące projektowania, wyceny, budowy i dokumentowania maszyn przemysłowych.

System ma łączyć następujące obszary:

- konstrukcję mechaniczną i strukturę maszyny;
- komponenty, podzespoły i części zamienne;
- katalog producentów i dostawców;
- automatyczny import produktów i cen z linków do różnych sklepów internetowych;
- historię ofert i zmian cen;
- zestawienia materiałowe (BOM);
- szafy sterownicze i aparaturę elektryczną;
- automatykę przemysłową, PLC, HMI, napędy i sygnały I/O;
- instalacje pneumatyczne;
- dokumentację techniczną i pliki CAD;
- kosztorysy, budżety i raporty;
- rewizje projektów oraz historię zmian;
- użytkowników, organizacje i uprawnienia.

Główna zasada: każda maszyna ma własną hierarchiczną strukturę, komponenty, dokumentację, zestawienia materiałowe, historię rewizji i kosztorys. Każdy komponent powinien mieć kartę zawierającą dane techniczne, producenta, numer katalogowy, źródła ofert, historię cen i powiązane dokumenty.

Aplikacja nie ma początkowo zastępować SolidWorks, EPLAN ani AutoCAD. Ma zarządzać informacjami i dokumentacją pochodzącą z tych narzędzi oraz integrować dane pomiędzy obszarami inżynierskimi.

# 2. USTALONE DECYZJE PROJEKTOWE

Poniższe decyzje są wymaganiami projektu:

- System obsługuje wiele niezależnych firm (Multi-Tenant).
- Każda firma ma własnych użytkowników, projekty, oferty, kosztorysy i dokumentację.
- Użytkownik może należeć do więcej niż jednej organizacji.
- Dane organizacji muszą być logicznie odseparowane.
- Publiczna rejestracja użytkowników jest wyłączona.
- Konta są tworzone przez administratora lub zaproszenia.
- Pierwsza wersja interfejsu jest w języku polskim.
- Domyślna lokalizacja to `pl-PL`, strefa czasowa `Europe/Warsaw`, a domyślna waluta `PLN`.
- Dokumenty i pliki są przechowywane na trwałym wolumenie dyskowym Hostinger VPS.
- PostgreSQL przechowuje metadane plików, relacje i uprawnienia, a nie zawartość dużych plików binarnych.
- Aplikacja działa w Docker Compose.
- Kod jest wersjonowany w GitHub.
- Wdrożenie produkcyjne następuje wyłącznie z zatwierdzonej wersji i po przejściu wymaganych kontroli.

# 3. STOS TECHNOLOGICZNY

## 3.1. Frontend

- Next.js;
- React;
- TypeScript w trybie `strict`;
- Tailwind CSS;
- architektura feature-based;
- komponenty wielokrotnego użytku;
- klient API generowany na podstawie OpenAPI, jeśli będzie to praktyczne.

## 3.2. Backend

- Python;
- Django;
- Django REST Framework;
- Django ORM;
- Django Migrations;
- REST API;
- OpenAPI / Swagger;
- Gunicorn w środowisku produkcyjnym.

## 3.3. Baza danych i zadania asynchroniczne

- PostgreSQL jako główna relacyjna baza danych;
- Redis jako broker i backend kolejkowania zadań Celery;
- Celery do wykonywania zadań w tle;
- Celery Beat do harmonogramowania cyklicznych zadań, w tym odświeżania cen.

Redis nie jest główną bazą danych. Dane biznesowe muszą być trwale zapisane w PostgreSQL.

## 3.4. Import stron internetowych

- oficjalne API dostawców, jeśli jest dostępne;
- odczyt danych Schema.org / JSON-LD;
- parsowanie HTML i metadanych;
- Playwright jako opcjonalny mechanizm obsługi stron renderowanych przez JavaScript;
- osobne adaptery ekstrakcji dla witryn wymagających indywidualnej logiki.

## 3.5. Infrastruktura i jakość

- Docker i Docker Compose;
- Caddy jako reverse proxy i dostawca HTTPS;
- Hostinger VPS z Ubuntu Server;
- GitHub i GitHub Actions;
- Pytest i pytest-django;
- Coverage.py;
- Hypothesis;
- Vitest;
- React Testing Library;
- Playwright do testów E2E;
- Ruff;
- mypy lub Pyright;
- Import-Linter;
- Bandit;
- pip-audit;
- kontrola podatności zależności frontendowych.

Wersje zależności muszą być stabilne, kompatybilne i przypięte. Aktualizacje należy wykonywać świadomie, z testami.

# 4. ARCHITEKTURA APLIKACJI

Wymagana architektura to **Modular Monolith + Domain-Driven Design (DDD) + Clean Architecture**. Hexagonal Architecture należy stosować tam, gdzie przynosi praktyczną korzyść.

Dodatkowe zasady:

- SOLID;
- Separation of Concerns;
- DRY;
- KISS;
- YAGNI;
- Dependency Inversion;
- jawne granice modułów (Bounded Contexts);
- brak cyklicznych zależności.

Nie tworzyć mikroserwisów na początku projektu. Aplikacja ma być modularnym monolitem z jednym głównym backendem i jedną relacyjną bazą danych.

## 4.1. Warstwy modułów

W bardziej złożonych domenach rozdzielić:

1. **Domain** — encje, obiekty wartościowe, reguły i niezmienniki biznesowe.
2. **Application** — przypadki użycia, komendy, zapytania i koordynacja operacji.
3. **Infrastructure** — Django ORM, PostgreSQL, pliki, kolejki i integracje.
4. **Presentation** — REST API, serializery i obsługa HTTP.

Reguły:

- logika biznesowa nie może być umieszczana w widokach API;
- serializery nie mogą zawierać rozbudowanej logiki biznesowej;
- domena nie powinna bezpośrednio zależeć od Django ORM;
- abstrakcje i wzorce projektowe wprowadzać tylko wtedy, gdy są uzasadnione;
- proste operacje CRUD mogą pozostać proste;
- zależności powinny być skierowane do wewnątrz architektury;
- ważne decyzje architektoniczne zapisywać jako ADR.

# 5. ARCHITEKTURA WIELOFIRMOWA (MULTI-TENANT)

System obsługuje wiele niezależnych organizacji.

## 5.1. Organizacje

Każda organizacja posiada:

- nazwę i unikalny identyfikator;
- dane firmy i ustawienia;
- własnych użytkowników i członkostwa;
- projekty i strukturę maszyn;
- własne dane zakupowe, oferty i kosztorysy;
- dokumentację i pliki;
- historię operacji.

## 5.2. Model izolacji

Początkowo zastosować **Shared PostgreSQL Database + Shared Schema + Organization/Tenant ID**.

Każdy rekord należący do organizacji musi być powiązany z organizacją. Dotyczy to co najmniej projektów, elementów katalogu organizacji, ofert dostawców, kosztorysów, dokumentów, szaf, rewizji i członkostw.

Rozdzielić:

- globalne dane referencyjne, zarządzane przez platformę;
- dane prywatne organizacji;
- dane projektu i jego historyczne snapshoty.

Oferty dostawców i historia cen utworzone przez daną organizację są prywatne dla tej organizacji, chyba że w przyszłości zostanie wprowadzona jawna funkcja współdzielenia danych.

## 5.3. Reguły bezpieczeństwa tenantów

- Użytkownik musi mieć aktywne członkostwo w aktywnej organizacji.
- Użytkownik może należeć do wielu organizacji.
- Zmiana aktywnej organizacji musi być jawna i weryfikowana przez backend.
- Nie ufać `organization_id` przesłanemu przez klienta bez sprawdzenia członkostwa i uprawnień.
- Każdy odczyt, zapis, eksport i pobranie pliku musi sprawdzać kontekst organizacji.
- Nie polegać na ukrywaniu elementów interfejsu jako zabezpieczeniu.
- Używać ograniczeń unikalności uwzględniających organizację.
- Rozważyć PostgreSQL Row Level Security jako dodatkową warstwę obrony, po analizie integracji z Django i transakcjami.
- Testować próby dostępu do danych innych organizacji przez identyfikatory, endpointy, eksporty i pliki.

## 5.4. Podstawowe encje organizacyjne

- `User`;
- `Organization`;
- `OrganizationMembership`;
- `OrganizationInvitation`;
- `ProjectMembership`;
- `Role` / `Permission`;
- `AuditLog`.

Rola użytkownika jest przypisana do konkretnej organizacji. Uprawnienia do projektu mogą dodatkowo ograniczać dostęp.

# 6. LOGOWANIE I ZARZĄDZANIE UŻYTKOWNIKAMI

Użyć Django Authentication System oraz własnego modelu użytkownika opartego na `AbstractUser`. Własny model użytkownika musi powstać przed pierwszą migracją bazy danych.

Funkcjonalności:

- logowanie adresem email i hasłem;
- wylogowanie;
- zmiana i reset hasła;
- potwierdzenie adresu email;
- zaproszenia do organizacji;
- aktywowanie i dezaktywowanie kont;
- zarządzanie sesjami;
- historia logowań;
- opcjonalne MFA w późniejszym etapie.

Preferować bezpieczne sesje Django i cookies. Nie przechowywać tokenów uwierzytelniających w `localStorage`.

## 6.1. Zaproszenia

Publiczna rejestracja jest wyłączona. Konto może utworzyć administrator lub osoba zaproszona.

Proces zaproszenia:

1. Administrator wybiera organizację, adres email i rolę.
2. System generuje jednorazowe zaproszenie.
3. Użytkownik otrzymuje email z linkiem.
4. Użytkownik zakłada konto albo loguje się na istniejące konto.
5. System weryfikuje token, adres email, termin ważności i organizację.
6. Po zaakceptowaniu tworzone jest członkostwo.

Token zaproszenia musi być losowy, jednorazowy, mieć termin ważności i być przechowywany w bazie w postaci hasha. Musi istnieć możliwość unieważnienia zaproszenia. Testować ponowne użycie tokenu i próby akceptacji przez niewłaściwe konto.

## 6.2. Role

Proponowane role organizacyjne:

- Organization Owner;
- Organization Admin;
- Project Manager;
- Engineer;
- Electrical Engineer;
- Automation Engineer;
- Procurement;
- Viewer.

Oddzielić administrację platformą, administrację organizacją i uprawnienia projektowe. Każde chronione żądanie musi być autoryzowane po stronie backendu.

## 6.3. Bezpieczeństwo uwierzytelniania

- Argon2 do haszowania haseł;
- HTTPS w produkcji;
- cookies `HttpOnly`, `Secure` i odpowiednio ustawione `SameSite`;
- CSRF protection;
- ograniczanie prób logowania;
- neutralne komunikaty błędów logowania;
- bezpieczne tokeny resetowania hasła;
- wygasanie i unieważnianie sesji;
- brak sekretów w repozytorium.

# 7. JĘZYK I USTAWIENIA REGIONALNE

Pierwsza wersja interfejsu ma być w języku polskim.

- język: `pl-PL`;
- strefa czasowa: `Europe/Warsaw`;
- domyślna waluta: `PLN`;
- format dat, liczb i kwot zgodny z polskimi ustawieniami;
- pełna obsługa UTF-8 i polskich znaków.

Nazwy klas, zmiennych, tabel, funkcji i identyfikatorów w kodzie powinny być po angielsku. Dokumentacja projektowa może być po polsku. Architekturę przygotować do dodania kolejnych języków w przyszłości.

# 8. MODUŁY BIZNESOWE

## 8.1. Project Management

- tworzenie i edycja projektów;
- numeracja, nazwa i opis;
- klient i informacje dodatkowe;
- status, terminy i budżet;
- przypisywanie użytkowników;
- archiwizacja;
- historia zmian i rewizje.

Każdy projekt należy do dokładnie jednej organizacji.

## 8.2. Machine Structure

Hierarchia: **Maszyna → Zespół → Podzespół → Komponent**.

Funkcje:

- dowolna liczba poziomów;
- dodawanie, edycja i przenoszenie elementów;
- kopiowanie zespołów;
- ponowne używanie wzorców podzespołów;
- ilości i jednostki;
- oznaczenia techniczne;
- dokumentacja przypisana do elementów;
- automatyczne wyliczanie kosztów zespołów.

## 8.3. Component Catalog

Centralny katalog komponentów, z rozdzieleniem danych globalnych i prywatnych danych organizacji.

Karta komponentu może zawierać:

- nazwę i opis;
- producenta;
- numer katalogowy producenta / MPN;
- kategorię;
- parametry techniczne;
- jednostkę;
- zdjęcie;
- dokumentację;
- link producenta;
- zastosowania w projektach;
- oferty sprzedawców;
- historię cen.

Ten sam komponent może występować w wielu projektach. Każde użycie w projekcie musi zachowywać własną ilość, oznaczenie, jednostkę, cenę historyczną i inne dane wymagane do odtworzenia zatwierdzonego kosztorysu.

## 8.4. Automatic Product & Price Import — NOWY MODUŁ

### Cel

Użytkownik powinien móc wkleić adres URL produktu ze sklepu internetowego lub strony dostawcy. Aplikacja automatycznie próbuje odczytać dane produktu i ofertę cenową, niezależnie od tego, czy strona należy do jednego konkretnego sklepu.

Nie zakładać, że istnieje jeden wspólny format wszystkich sklepów. Mechanizm ma być rozszerzalny i działać warstwowo. Nie gwarantować obsługi każdej strony: część witryn może blokować automatyczne pobieranie, wymagać logowania, CAPTCHA albo nie udostępniać ceny. W takich przypadkach aplikacja ma wyświetlić czytelny status i umożliwić ręczne uzupełnienie danych.

### 8.4.1. Dane do odczytu

Jeśli są dostępne, próbować pobrać:

- nazwę produktu;
- producenta;
- numer katalogowy producenta (MPN);
- kod produktu sprzedawcy;
- opis;
- zdjęcie lub adres zdjęcia;
- cenę;
- walutę;
- informację netto/brutto/nieznane;
- stawkę VAT, jeśli jest jednoznacznie dostępna;
- dostępność/status magazynowy;
- jednostkę sprzedaży;
- nazwę sprzedawcy;
- oryginalny adres URL;
- datę i godzinę pobrania;
- wybrany wariant produktu, jeśli strona go udostępnia.

Nie zgadywać danych, których nie da się wiarygodnie odczytać. Nieznane pola pozostawić puste lub oznaczyć jako niezweryfikowane.

### 8.4.2. Priorytet metod ekstrakcji

Stosować następującą kolejność:

1. Oficjalne API dostawcy, jeśli jest dostępne i dozwolone.
2. Ustrukturyzowane dane Schema.org / JSON-LD, w szczególności `Product` i `Offer`.
3. Metadane Open Graph i inne jawne metadane strony.
4. Parsowanie HTML z użyciem adaptera ogólnego.
5. Odczyt strony renderowanej przez JavaScript przy użyciu Playwright, gdy jest to uzasadnione i dozwolone.
6. Ręczna korekta lub uzupełnienie danych przez użytkownika.

Nie opierać systemu na jednej stronie ani jednym dostawcy.

### 8.4.3. Architektura adapterów

Zbudować rozszerzalny mechanizm ekstrakcji:

- wspólny interfejs ekstraktora;
- ogólny ekstraktor dla standardowych metadanych;
- dedykowane adaptery dla stron, które wymagają indywidualnej obsługi;
- normalizację danych do wspólnego modelu;
- osobne adaptery bez modyfikowania logiki katalogu komponentów.

Dodanie obsługi nowego sklepu nie powinno wymagać przepisywania głównego modułu komponentów ani logiki cen.

### 8.4.4. Przepływ importu

1. Użytkownik wkleja URL.
2. Backend waliduje format i bezpieczeństwo adresu.
3. Tworzone jest asynchroniczne zadanie importu.
4. Worker pobiera i analizuje stronę.
5. Ekstraktor normalizuje znalezione dane.
6. System próbuje rozpoznać sprzedawcę.
7. System sprawdza duplikaty produktu na podstawie producenta, MPN i innych danych.
8. Użytkownik otrzymuje ekran podglądu odczytanych danych.
9. Użytkownik może poprawić pola, potwierdzić lub odrzucić import.
10. Po zatwierdzeniu komponent i oferta sprzedawcy są zapisywane.
11. Tworzony jest niezmienny wpis historii ceny.

Nie dodawać automatycznie niezweryfikowanych danych do katalogu jako danych zatwierdzonych. Użytkownik musi widzieć, które wartości zostały odczytane automatycznie, które są niepewne, a które edytował ręcznie.

### 8.4.5. Statusy importu

Obsługiwać co najmniej:

- Pending;
- Processing;
- Successful;
- Partially Successful;
- Failed;
- Awaiting Manual Review.

Błąd pobrania nie może nadpisywać ostatniej prawidłowo pobranej ceny.

### 8.4.6. Oferty i historia cen

Oddzielić katalog komponentów od ofert produktów u sprzedawców.

Jeden komponent może mieć wiele ofert, każda z własnym źródłowym URL.

Każda oferta powinna przechowywać:

- komponent;
- sprzedawcę;
- oryginalny URL;
- cenę ostatnio odczytaną;
- walutę ISO 4217;
- status VAT: netto, brutto lub nieznany;
- stawkę VAT, jeżeli jest potwierdzona;
- jednostkę sprzedaży;
- dostępność;
- wariant produktu;
- datę ostatniej próby;
- datę ostatniego poprawnego odczytu;
- status oferty;
- informację o metodzie ekstrakcji.

Każdy poprawny odczyt ceny zapisuje osobny, niezmienny `PriceSnapshot`. Nie nadpisywać i nie usuwać historycznych obserwacji cen.

Przechowywać osobno datę pobrania i, jeśli jest dostępna, datę aktualizacji lub obowiązywania ceny podaną przez źródło.

Nie porównywać bezpośrednio cen o różnych walutach, statusie VAT lub jednostkach bez jawnej normalizacji. Nie prezentować ceny jako netto/brutto, jeżeli źródło tego nie potwierdza.

### 8.4.7. Odświeżanie cen

Umożliwić:

- ręczne odświeżenie ceny;
- konfigurowalny harmonogram automatycznego odświeżania;
- podgląd daty ostatniego poprawnego odczytu;
- historię cen i wykres zmian;
- porównywanie ofert dostawców;
- oznaczenie ofert nieaktualnych;
- powiadomienia o zmianie ceny, jeśli organizacja je włączy.

Nie odpytwać sklepów z nadmierną częstotliwością. Harmonogram, limity i przerwy między zapytaniami muszą respektować ograniczenia źródeł. Nie wykonywać niepotrzebnych żądań, gdy dane są świeże.

### 8.4.8. Integracja z kosztorysem

- Kosztorys może korzystać z wybranej oferty komponentu.
- Użytkownik musi widzieć źródło ceny, walutę, status VAT i datę odczytu.
- Zatwierdzony kosztorys przechowuje historyczny snapshot wykorzystanej ceny.
- Późniejsze odświeżenie oferty nie może zmieniać zatwierdzonego kosztorysu.
- Użytkownik może świadomie zaktualizować cenę w niezakończonym projekcie.

### 8.4.9. Ochrona i ograniczenia pobierania stron

Moduł pobierania URL musi być traktowany jako powierzchnia wysokiego ryzyka i zabezpieczony przed SSRF.

Wymagania:

- akceptować wyłącznie protokoły HTTP i HTTPS;
- blokować localhost, loopback, prywatne i link-local adresy IPv4 oraz IPv6;
- blokować adresy usług metadanych chmurowych;
- weryfikować DNS i adres IP przed połączeniem;
- ponownie weryfikować każdy redirect;
- zabezpieczyć się przed DNS rebinding;
- uniemożliwić dostęp do usług wewnętrznych Docker, paneli administracyjnych i portów infrastruktury;
- stosować timeouty połączeń i odczytu;
- ograniczać rozmiar odpowiedzi i pobieranych zasobów;
- ograniczać liczbę równoległych zadań i liczbę zapytań do domeny;
- nie przesyłać cookies, tokenów ani danych logowania użytkownika do zewnętrznych witryn;
- nie wykonywać pobranych plików;
- uruchamiać Playwright w izolowanym środowisku workerów z ograniczonym dostępem sieciowym i zasobami;
- nie omijać CAPTCHA, logowania, paywalli ani zabezpieczeń antybotowych;
- respektować regulaminy, prawa i polityki dostępu źródeł;
- logować domenę, wynik i czas próby bez zapisywania wrażliwych danych.

Jeżeli witryna blokuje automatyczne pobieranie lub wymaga uwierzytelnienia, nie próbować obchodzić zabezpieczeń. Zwrócić status wymagający ręcznego uzupełnienia lub oficjalnej integracji.

### 8.4.10. Testowanie ekstrakcji

Testy nie mogą zależeć od bieżącej dostępności zewnętrznych sklepów. Używać zapisanych fixture HTML/JSON-LD, kontrolowanych odpowiedzi i mocków.

Testować:

- JSON-LD Product i Offer;
- różne formaty cen i separatorów dziesiętnych;
- różne waluty;
- ceny netto, brutto i nieznany status VAT;
- brak ceny;
- kilka ofert na jednej stronie;
- warianty produktu;
- brak MPN;
- błędne lub niekompletne metadane;
- strony renderowane przez JavaScript;
- timeouty i błędy HTTP;
- redirecty;
- duplikaty produktów;
- historię cen;
- błędy workerów i ponawianie zadań;
- limity zapytań;
- SSRF, DNS rebinding i złośliwe redirecty;
- próby dostępu do hostów i usług wewnętrznych;
- izolację danych ofert między organizacjami.

## 8.5. Procurement

- baza dostawców;
- dane kontaktowe;
- przypisanie dostawcy do ofert;
- oferty i zamówienia;
- historia cen;
- terminy dostaw;
- status zamówienia;
- porównywanie cen;
- eksport zestawień zakupowych.

Dane zakupowe są prywatne dla organizacji.

## 8.6. Bill of Materials (BOM)

Automatyczne zestawienie materiałowe dla całej maszyny i wybranych zespołów.

Pola: nazwa, producent, MPN, ilość, jednostka, cena jednostkowa, waluta, status VAT, wartość łączna, dostawca i lokalizacja w strukturze maszyny.

Eksport do Excel i PDF.

## 8.7. Electrical Engineering

- szafy sterownicze;
- aparatura i oznaczenia;
- PLC, falowniki, zasilacze, zabezpieczenia, przekaźniki i listwy;
- rozmieszczenie urządzeń;
- schematy PDF;
- pliki EPLAN;
- listy kabli i sygnałów;
- BOM elektryczny.

W przyszłości można dodać wizualny edytor rozmieszczenia aparatury. Nie budować początkowo zamiennika EPLAN.

## 8.8. Automation

- sterowniki PLC;
- moduły wejść i wyjść;
- konfiguracja I/O;
- adresy i opisy sygnałów;
- HMI;
- napędy i falowniki;
- sieci przemysłowe;
- dokumentacja programów PLC.

## 8.9. Pneumatics

- siłowniki;
- zawory;
- przewody i złączki;
- zespoły przygotowania powietrza;
- schematy pneumatyczne;
- komponenty i koszt instalacji.

## 8.10. Documentation

Obsługiwane typy plików powinny obejmować co najmniej PDF, DWG, DXF, STEP/STP, STL, dokumenty Office, obrazy, schematy i instrukcje.

Dokument może być powiązany z organizacją, projektem, maszyną, zespołem, komponentem, szafą lub urządzeniem.

## 8.11. Cost Management

- koszty mechaniki;
- koszty elektryki;
- koszty automatyki;
- koszty pneumatyki;
- koszty komponentów;
- robocizna i usługi zewnętrzne;
- budżety i marże;
- VAT i waluty;
- porównanie budżetu z rzeczywistym kosztem;
- kosztorysy i raporty.

Wszystkie obliczenia finansowe muszą używać `Decimal`, nigdy `float`.

## 8.12. Revisions

- numer rewizji;
- data i autor;
- opis zmian;
- status zatwierdzenia;
- porównywanie rewizji;
- możliwość odtworzenia poprzedniego stanu.

Zatwierdzone rewizje muszą zachować historyczny stan danych i cen.

## 8.13. Reporting

Raporty kosztów, komponentów, zakupów, brakujących elementów, dokumentacji, zmian i aktywności. Eksport PDF i Excel.

# 9. DOKUMENTACJA I MAGAZYN PLIKÓW NA VPS

Pliki przechowywać na trwałym wolumenie Docker na Hostinger VPS. PostgreSQL przechowuje metadane, relacje i uprawnienia, nie duże pliki binarne.

Przykładowy logiczny układ:

```text
storage/
  organizations/
    {organization_uuid}/
      projects/
        {project_uuid}/
          documents/
          cad/
          electrical/
          pneumatic/
          images/
          exports/
```

Ścieżki fizyczne muszą być generowane przez backend. Nie przyjmować ścieżek systemowych od użytkownika. Sam UUID nie jest mechanizmem autoryzacji.

Wymagania:

- prywatny magazyn, bez publicznego listowania plików;
- pobieranie po sprawdzeniu uprawnień przez backend;
- walidacja rozszerzenia, MIME, rozmiaru i sygnatury pliku, gdzie to możliwe;
- ochrona przed path traversal;
- limity rozmiaru;
- zapis autora, organizacji, daty i historii;
- opcjonalne skanowanie antywirusowe;
- nie wykonywać ani automatycznie nie renderować nieznanych plików;
- trwałość po restarcie i przebudowaniu kontenerów.

# 10. MODEL DANYCH — GŁÓWNE ENCJE

Docelowy diagram ERD musi zostać przygotowany i zatwierdzony przed implementacją.

Główne encje obejmują:

- `User`;
- `Organization`;
- `OrganizationMembership`;
- `OrganizationInvitation`;
- `Project`;
- `ProjectMembership`;
- `MachineModule`;
- `Component`;
- `OrganizationComponent`;
- `ProjectComponent`;
- `Supplier`;
- `SupplierProductOffer`;
- `PriceSnapshot`;
- `PriceImportJob`;
- `PriceSourceAdapter` lub równoważną konfigurację adapterów;
- `Cabinet`;
- `CabinetDevice`;
- `ElectricalSignal`;
- `PLCDevice`;
- `PneumaticDevice`;
- `Document`;
- `Revision`;
- `CostEstimate`;
- `CostItem`;
- `AuditLog`.

Nazwy i ostateczne relacje należy dopracować w ERD. Nie tworzyć jednej wielkiej tabeli.

Wymagania bazodanowe:

- klucze główne i obce;
- integralność referencyjna;
- ograniczenia unikalności uwzględniające organizację;
- indeksy dla często filtrowanych i wyszukiwanych pól;
- transakcje dla operacji krytycznych;
- kontrolowane usuwanie i archiwizacja;
- migracje;
- historyczne snapshoty cen i zatwierdzonych kosztorysów.

# 11. FRONTEND I UX/UI

Interfejs ma być profesjonalny i przeznaczony do codziennej pracy inżynierskiej.

Priorytety:

- przejrzystość;
- szybka nawigacja;
- czytelne tabele i formularze;
- filtrowanie i wyszukiwanie;
- hierarchiczny widok struktury maszyny;
- dashboard organizacji i projektu;
- podgląd ofert i historii cen;
- statusy importowania produktów;
- responsywność dla komputera i tabletu.

Główne obszary nawigacji: Dashboard, Projekty, Struktura maszyn, Katalog komponentów, Oferty i dostawcy, BOM, Elektryka, Automatyka, Pneumatyka, Dokumentacja, Kosztorysy, Raporty, Użytkownicy i Ustawienia.

Użytkownik powinien widzieć i przełączać wyłącznie organizacje, do których ma aktywne członkostwo.

# 12. TESTY I KONTROLA JAKOŚCI

Testowanie jest obowiązkową częścią każdej funkcjonalności.

## Backend

- Pytest i pytest-django;
- testy jednostkowe logiki domenowej;
- testy integracyjne z PostgreSQL;
- testy API;
- testy transakcji i ograniczeń bazy;
- testy autoryzacji i tenant isolation;
- testy zadań Celery.

## Frontend

- Vitest;
- React Testing Library;
- Playwright do kluczowych scenariuszy E2E.

## Architektura i bezpieczeństwo

- Ruff;
- mypy lub Pyright;
- Import-Linter;
- Bandit;
- pip-audit;
- kontrola podatności zależności frontendowych;
- testy OWASP dla istotnych przepływów.

## Cele pokrycia

- backend ogółem: minimum 80%;
- Domain i Application: minimum 90%;
- wszystkie zdefiniowane scenariusze krytycznych kalkulacji finansowych muszą mieć testy.

Pokrycie kodu nie jest jedynym wskaźnikiem jakości. Testy mają sprawdzać rzeczywiste zachowanie i przypadki brzegowe.

Każda poprawka błędu musi mieć test regresyjny. Nie wolno usuwać testów tylko po to, aby uzyskać zielony wynik CI.

# 13. GITHUB ACTIONS — CI/CD

Przy każdym Pull Request uruchamiać, stosownie do zakresu zmian:

1. linting i formatowanie;
2. sprawdzanie typów;
3. testy jednostkowe;
4. testy integracyjne z PostgreSQL;
5. testy API;
6. testy frontendowe;
7. testy architektury;
8. kontrole bezpieczeństwa zależności;
9. budowanie obrazów Docker.

Wymagane kontrole muszą blokować scalanie zmian, jeśli nie przejdą. Produkcję wdrażać wyłącznie z zatwierdzonej wersji po pozytywnych kontrolach. Migracje produkcyjne wymagają kontrolowanej procedury i backupu.

# 14. DOCKER I HOSTINGER VPS

Docelowe usługi Docker Compose:

1. **Caddy** — reverse proxy i HTTPS.
2. **Frontend** — Next.js.
3. **Backend** — Django + Gunicorn.
4. **PostgreSQL** — relacyjna baza danych.
5. **Redis** — broker Celery i backend kolejkowania.
6. **Celery Worker** — import produktów, odświeżanie cen i inne zadania asynchroniczne.
7. **Celery Beat** — harmonogram cyklicznych zadań, w tym odświeżania ofert.

Playwright może działać w dedykowanym, odizolowanym środowisku workerów. Nie uruchamiać niekontrolowanego kodu przeglądarki w procesie obsługującym zwykłe żądania API.

Wymagania:

- osobne Dockerfile dla frontend i backend;
- osobne konfiguracje development i production;
- trwałe wolumeny PostgreSQL i dokumentacji;
- prywatna sieć Docker;
- health checks;
- logowanie;
- zmienne środowiskowe i sekrety poza repozytorium;
- brak publicznego portu PostgreSQL i Redis;
- limity zasobów dla workerów;
- poprawna obsługa restartu i ponawiania zadań;
- kontrolowane migracje.

Nie wykonywać automatycznych, niekontrolowanych migracji produkcyjnych przy starcie każdego kontenera.

# 15. BACKUP I ODTWARZANIE

Obowiązkowo:

- codzienny backup PostgreSQL;
- backup katalogu dokumentacji;
- kopie przechowywane poza głównym VPS;
- szyfrowanie kopii;
- kontrola poprawności backupów;
- regularne testy odtwarzania;
- udokumentowana procedura odzyskiwania systemu.

Backup bazy i plików musi być skoordynowany tak, aby po odtworzeniu metadane nadal wskazywały właściwe pliki. Określić retencję kopii i docelowe parametry RPO/RTO podczas projektowania wdrożenia.

# 16. STRUKTURA REPOZYTORIUM

Przykładowa struktura do dopracowania na etapie architektury:

```text
machine-engineering/
  MEMS_MASTER_SPECIFICATION_v1.2.md
  AGENTS.md
  README.md
  docker-compose.yml
  .env.example
  .gitignore
  frontend/
  backend/
  storage/                 # trwały wolumen, nie śledzić plików użytkowników w Git
  infrastructure/
    Caddyfile
  docs/
    ARCHITECTURE.md
    DOMAIN_MODEL.md
    DATABASE_SCHEMA.md
    MULTI_TENANCY.md
    SECURITY.md
    TESTING.md
    CODING_STANDARDS.md
    DEPLOYMENT.md
    API_CONVENTIONS.md
    BACKUP_RECOVERY.md
    PRICE_IMPORT.md
    ADR/
```

# 17. ZASADY PRACY CODEX

Codex ma działać zgodnie z profesjonalnym procesem inżynierii oprogramowania.

- Nie generować całej aplikacji jednorazowo.
- Dzielić implementację na małe, weryfikowalne etapy.
- Przed zmianami analizować istniejącą architekturę i `AGENTS.md`.
- Nie zmieniać stosu technologicznego bez uzasadnienia i zatwierdzenia.
- Nie omijać testów ani nie ukrywać błędów.
- Nie przechowywać sekretów w kodzie ani repozytorium.
- Nie wykonywać niebezpiecznych operacji na produkcyjnej bazie.
- Nie usuwać danych bez jawnej procedury.
- Nie dodawać niepotrzebnych abstrakcji.
- Dokumentować istotne decyzje jako ADR.
- Aktualizować dokumentację po zmianach architektonicznych.
- Przy nowych integracjach zewnętrznych uwzględniać limity, błędy i bezpieczeństwo.

Każda funkcjonalność jest zakończona dopiero wtedy, gdy:

1. kod jest zaimplementowany;
2. testy są przygotowane i przechodzą;
3. kontrola jakości przechodzi;
4. dokumentacja jest aktualna;
5. kryteria akceptacji są spełnione;
6. znane ograniczenia są opisane.

# 18. PLAN REALIZACJI

## Etap 0 — Architektura i dokumentacja

- analiza wymagań;
- diagram C4;
- diagram ERD;
- model domenowy DDD;
- granice Bounded Contexts;
- model Multi-Tenant;
- model użytkowników i uprawnień;
- projekt importu produktów i cen;
- model ofert i snapshotów cen;
- analiza bezpieczeństwa SSRF;
- plan magazynu plików;
- strategia testowania;
- AGENTS.md i pozostałe dokumenty techniczne.

## Etap 1 — Fundament techniczny

- repozytorium;
- frontend i backend;
- PostgreSQL;
- Docker Compose;
- GitHub Actions;
- podstawowe testy i logowanie.

## Etap 2 — Organizacje i użytkownicy

- Organization;
- własny User;
- członkostwa;
- zaproszenia;
- logowanie i sesje;
- role i uprawnienia;
- izolacja danych;
- testy bezpieczeństwa Multi-Tenant.

Ten etap musi być dokładnie przetestowany przed wprowadzeniem danych biznesowych.

## Etap 3 — Projekty i struktura maszyn

- projekty;
- użytkownicy projektu;
- statusy;
- hierarchiczna struktura maszyn;
- zespoły i podzespoły.

## Etap 4 — Katalog komponentów

- producenci;
- komponenty;
- kategorie;
- parametry;
- jednostki;
- dokumentacja komponentów.

## Etap 5 — Dostawcy i automatyczny import cen

- dostawcy;
- oferty;
- import URL;
- ekstrakcja danych;
- podgląd i zatwierdzanie;
- adaptery źródeł;
- historia cen;
- odświeżanie ręczne i automatyczne;
- Redis, Celery Worker i Celery Beat;
- testy SSRF i bezpieczeństwa importu.

## Etap 6 — BOM i kosztorysy

- BOM;
- ceny historyczne;
- kalkulacje;
- budżety;
- raporty;
- eksport Excel i PDF.

## Etap 7 — Elektryka i automatyka

- szafy;
- aparatura;
- schematy;
- PLC;
- HMI;
- I/O;
- napędy.

## Etap 8 — Pneumatyka i dokumentacja

- komponenty pneumatyczne;
- schematy;
- magazyn plików;
- dokumentacja CAD.

## Etap 9 — Rewizje i raportowanie

- wersjonowanie;
- historia zmian;
- zatwierdzanie;
- raporty końcowe.

## Etap 10 — Produkcja

- testy końcowe;
- audyt bezpieczeństwa;
- backup i odtwarzanie;
- konfiguracja Hostinger VPS;
- HTTPS;
- monitoring;
- wdrożenie Docker;
- dokumentacja administratora.

# 19. PIERWSZE ZADANIE DLA CODEX

Na podstawie tej specyfikacji wykonaj analizę i przygotuj projekt architektury. **Nie rozpoczynaj implementacji funkcjonalności biznesowych.**

Najpierw przygotuj:

1. diagram C4 systemu;
2. diagram ERD PostgreSQL;
3. model domenowy DDD;
4. granice Bounded Contexts i zależności modułów;
5. model Multi-Tenant i izolacji danych;
6. model użytkowników, zaproszeń i uprawnień;
7. projekt sesji i autoryzacji API;
8. architekturę importu produktów i cen z różnych stron;
9. model `SupplierProductOffer`, `PriceSnapshot` i `PriceImportJob`;
10. przepływ zadań Celery i harmonogramowania Celery Beat;
11. analizę ochrony przed SSRF i izolacji Playwright;
12. projekt przechowywania dokumentów na VPS;
13. strukturę repozytorium;
14. `AGENTS.md`;
15. `ARCHITECTURE.md`, `DOMAIN_MODEL.md`, `DATABASE_SCHEMA.md`, `MULTI_TENANCY.md`, `SECURITY.md`, `TESTING.md`, `CODING_STANDARDS.md`, `DEPLOYMENT.md` i `PRICE_IMPORT.md`;
16. plan CI/CD;
17. plan wdrożenia i backupu;
18. plan etapów implementacji z kryteriami akceptacji.

Dla ważnych decyzji przedstaw uzasadnienie i możliwe alternatywy. Wskaż ryzyka, ograniczenia i funkcje, których nie da się zagwarantować, zwłaszcza w zakresie automatycznego odczytu cen z dowolnej strony internetowej.

Nie podejmuj samodzielnie nieodwracalnych decyzji. Nie rozpoczynaj implementacji do czasu przeglądu i zatwierdzenia architektury.

**Główna zasada:** poprawność danych, bezpieczeństwo izolacji organizacji, wiarygodność cen, historia zmian i możliwość długoterminowej rozbudowy są ważniejsze niż szybkie wygenerowanie dużej ilości kodu.
