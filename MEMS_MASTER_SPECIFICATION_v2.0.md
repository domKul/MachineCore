# MACHINE ENGINEERING MANAGEMENT SYSTEM (MEMS)
## MASTER PROJECT SPECIFICATION — VERSION 2.0

**Status:** główna instrukcja projektowa dla Codex, zastępująca v1.2.  
**Język:** polski (pl-PL).  
**Docelowe wdrożenie:** własny VPS (preferowany Hostinger), Docker Compose.

## 1. Cel i granice produktu

MEMS to centralna przestrzeń robocza do organizowania projektów inżynierskich. Użytkownik gromadzi zadania, części, dokumenty, zdjęcia, notatki i linki w jednym miejscu oraz obserwuje postęp projektu na interaktywnej mapie. System nie jest ERP, magazynem, edytorem CAD ani narzędziem do programowania PLC.

Obowiązująca hierarchia biznesowa: **Firma → Projekty → Foldery → Zawartość folderów**. Nie narzucać hierarchii maszyn, zespołów ani podzespołów. Foldery są uniwersalne i mają nazwy oraz opisy nadawane przez użytkownika. Nie tworzyć odrębnych modułów mechaniki, elektryki, pneumatyki, automatyki, zakupów, BOM, rewizji inżynierskich ani raportowania w MVP. Materiały tych dziedzin przechowywać w zwykłych folderach.

## 2. Interfejs i nawigacja

Profesjonalny, minimalistyczny interfejs aplikacji desktopowej w przeglądarce. Priorytet: komputer, następnie tablet i telefon. Jasny i ciemny motyw; preferencja zapisana w bazie. Spójne komponenty, dostępność klawiaturowa, czytelne stany ładowania, błędów i pustych widoków.

### 2.1. Stały lewy pasek

- Logo MEMS i przełącznik aktywnej firmy u góry.
- Lista projektów aktywnej firmy, przycisk dodania projektu.
- Kliknięcie nazwy projektu otwiera jego mapę w głównym obszarze oraz rozwija listę jego folderów. Strzałka umożliwia niezależne zwinięcie listy.
- Kliknięcie folderu otwiera jego zawartość w głównym obszarze. Nie wyświetlać zadań, dokumentów ani części w drzewie nawigacji.
- Wspólny katalog komponentów firmy dostępny jako oddzielna pozycja nawigacji.
- Na dole stale widoczne menu Ustawienia i Moje konto, otwierające podmenu ku górze. Ustawienia: firma, użytkownicy, zaproszenia i preferencje (według uprawnień). Konto: profil, hasło, wylogowanie.
- Na małych ekranach pasek może być zwijany. Główny obszar ma breadcrumb i własne przewijanie.

### 2.2. Widok firmy

Lista projektów z nazwą, opisem i postępem; możliwość otwarcia, utworzenia, edycji i archiwizacji projektu zgodnie z uprawnieniami. Bez rozbudowanych dashboardów analitycznych.

## 3. Projekty i foldery

Projekt: identyfikator, firma, nazwa, opis, status aktywny/archiwalny, autor, daty utworzenia i modyfikacji. Podczas tworzenia projektu użytkownik może od razu dodać dowolną liczbę folderów z własnymi nazwami i opisami. Foldery można później dodawać, edytować, porządkować i archiwizować. Nie wymagać szablonu branżowego. **Decyzją ADR-0007 foldery mogą być zagnieżdżane na dowolną głębokość.** Każdy folder może być folderem nadrzędnym, a nowy folder można utworzyć pod zaznaczonym węzłem mapy lub wybrać folder nadrzędny z listy.

## 4. Mapa projektu — centralny ekran

Użyć React Flow (`@xyflow/react`). Mapa ma przypominać mapę myśli, a nie listę etapów ani wykres Gantta. Na środku węzeł projektu, wokół niego węzły folderów głównych; foldery podrzędne łączą się z węzłem rodzica.

```mermaid
graph TD
 P[Modernizacja linii 174 — 64%]
 P --- A[Przygotowanie — 100%]
 P --- B[Mechanika — 100%]
 P --- C[Elektryka — 60%]
 P --- D[Automatyka — 40%]
 P --- E[Dokumentacja — 20%]
```

Przykład zakłada po pięć zadań w każdym folderze. Nazwy są przykładowe, nie stanowią obowiązkowych kategorii.

- Węzeł projektu: nazwa, całkowity postęp, liczba ukończonych i wszystkich zadań.
- Węzeł folderu: nazwa, skrócony opis, procent, pasek postępu, licznik zadań i kolor folderu wybierany z palety. Postęp i stan pokazuje również tekstowo, niezależnie od koloru folderu.
- Kliknięcie węzła folderu otwiera folder. Powrót do mapy przez nazwę projektu lub breadcrumb.
- Przesuwanie węzłów, zoom, pan, dopasowanie widoku do ekranu. Pozycje zapisywane w PostgreSQL. Układ wspólny dla projektu; zmiany tylko dla uprawnionych edytorów.
- Nowy folder automatycznie otrzymuje węzeł i połączenie z folderem nadrzędnym lub projektem; początkowe rozmieszczenie bez nakładania. Archiwizacja folderu obejmuje jego poddrzewo i usuwa je z aktywnego widoku.
- Mapa nie reprezentuje zależności wykonawczych między zadaniami. Nie tworzyć edytora dowolnych połączeń w MVP.
- Po zmianie zadań odświeżyć postęp bez konieczności ponownego logowania. Nie wymagać WebSocket w MVP.
- Wskaźnik zapisu układu jest małą kropką poza mapą: żółta podczas zapisu, zielona po zapisie i czerwona w razie błędu; nie może przesuwać płótna.

## 5. Zadania i postęp

Każdy folder ma zakładki **Zadania | Komponenty | Pliki | Notatki**. Wszystkie foldery mają identyczne możliwości, niezależnie od nazwy.

Zadanie: tytuł, opis opcjonalny, stan ukończone/nieukończone, autor, daty, opcjonalne załączniki. Umożliwić dodawanie, edycję, zaznaczanie ukończenia, ponowne otwarcie i usuwanie z potwierdzeniem. Prosta checklista może być częścią zadania, ale jej pozycje nie są osobnymi zadaniami w kalkulacji postępu.

Postęp folderu = liczba ukończonych aktywnych zadań / liczba wszystkich aktywnych zadań × 100%. Postęp projektu = analogiczna proporcja wszystkich aktywnych zadań ze wszystkich aktywnych folderów, nie średnia procentów folderów. Wszystkie zadania mają równą wagę. Pusty folder pokazuje 0% i informację „Brak zadań”. Pliki, części i notatki nie zwiększają postępu. Zaokrąglać wyłącznie na potrzeby prezentacji. Backend jest źródłem prawdy; nie przechowywać niezależnie edytowalnego procentu.

## 6. Wspólny katalog komponentów i koszty

Każda firma posiada prywatny, wielokrotnie używany katalog. Komponent zawiera nazwę, producenta, numer katalogowy, opis, cenę jednostkową, walutę, informację netto/brutto/nieznana, dostawcę, opcjonalny link produktowy, zdjęcia i dokumentację. Cena może być nieznana; nie utożsamiać jej z zerem.

W zakładce Komponenty folderu można wybrać część z katalogu lub utworzyć nową. Pozycja folderu wskazuje komponent, zawiera ilość, jednostkę, cenę przyjętą dla projektu i opcjonalny link właściwy dla tej pozycji. Tabela: nazwa, numer katalogowy, ilość, cena jednostkowa, wartość, link. Wartość = ilość × cena. Używać Decimal, nie float. Nie sumować różnych walut ani cen netto i brutto bez jawnego rozróżnienia; pokazać oddzielne sumy oraz brakujące ceny.

Cena katalogowa służy jako domyślna przy dodawaniu części. Zmiana ceny katalogowej nie nadpisuje istniejących pozycji projektowych. Aktualizacja ceny w folderze dotyczy tylko tego folderu; ewentualna aktualizacja katalogu wymaga odrębnej jawnej decyzji. Zachować historię zmian cen (stara i nowa wartość, waluta, typ ceny, źródło, czas, użytkownik). Nie budować systemu ofert, zamówień ani magazynu.

## 7. Agent AI — aktualizacja cen na żądanie

Jedyna funkcja AI wymagana w tej wersji: przycisk **Zaktualizuj ceny AI** w zakładce Komponenty folderu. Nie pobierać cen przy dodawaniu linku, w tle bez żądania ani według harmonogramu. Nie wyszukiwać samodzielnie innych sklepów.

### 7.1. Przepływ

1. Uprawniony użytkownik uruchamia aktualizację w aktualnym folderze.
2. Backend tworzy trwały rekord zadania aktualizacji i listę pozycji z linkami. Brak linku oznacza pominięcie. Użyć linku pozycji lub linku katalogowego.
3. Worker odwiedza wskazane publiczne strony produktowe i przekazuje niezbędną treść do modelu AI. Preferowana integracja OpenAI API przez adapter backendu; dostęp do stron wymaga rzeczywistego mechanizmu pobierania lub przeglądarki, nie samego modelu tekstowego.
4. Agent zwraca ustrukturyzowany wynik: identyfikacja produktu, cena, waluta, netto/brutto/nieznana, URL źródła, czas odczytu, status i uzasadnienie niepewności. Nie zgadywać ceny. Sprawdzać zgodność numeru katalogowego, wariantu i jednostki sprzedaży. Nie traktować kosztu dostawy ani ceny innego wariantu jako ceny części.
5. Interfejs pokazuje postęp, wynik dla każdej pozycji, starą i proponowaną cenę, różnicę oraz błędy. Użytkownik zatwierdza wybrane poprawne wyniki lub odrzuca je.
6. Backend ponownie sprawdza uprawnienia, zakres folderu i wersję ceny. W transakcji zapisuje zatwierdzone ceny i historię, po czym przelicza sumy. W razie konfliktu wymaga ponownego przeglądu.

### 7.2. Ograniczenia i bezpieczeństwo

- Niedostępna strona, blokada, wymagane logowanie, niezgodność produktu, brak ceny lub niejednoznaczność: pozostawić poprzednią wartość i pokazać powód. Nie omijać CAPTCHA ani kontroli dostępu.
- Dozwolone wyłącznie publiczne adresy HTTP/HTTPS; ochrona SSRF obejmuje DNS, przekierowania, IPv4/IPv6, adresy prywatne, loopback, link-local i metadane chmurowe. Kontrolować również żądania zasobów przeglądarki i ruch wychodzący workera.
- Treść stron jest niezaufana; nie wykonywać poleceń ze stron (prompt injection). Agent nie ma dostępu do sekretów, bazy, dokumentów użytkowników ani operacji zakupowych. Model proponuje dane, backend je waliduje i zapisuje po zatwierdzeniu.
- Limity czasu, rozmiaru odpowiedzi, równoległości, liczby linków i kosztu API; ponowienia ograniczone. Zapobiegać podwójnemu uruchomieniu i podwójnemu zapisowi. Obsłużyć częściowy sukces i restart workera.
- Klucz API wyłącznie po stronie serwera. Nie wysyłać zbędnych danych firmowych do dostawcy AI. Koszty API są odrębne od hostingu. Bez klucza API reszta aplikacji działa normalnie, a funkcja AI informuje o braku konfiguracji.
- Redis i Celery Worker można wprowadzić w etapie AI dla ręcznie uruchamianych zadań asynchronicznych. Redis nie jest źródłem prawdy. Nie używać Celery Beat ani harmonogramu cen. Playwright do odczytu stron tylko jeśli konieczny, w odizolowanym workerze.

## 8. Pliki, notatki i dokumentacja

Każdy folder przyjmuje różne typy plików: PDF, DOCX, XLSX, CSV, TXT, DWG, DXF, STEP, STL, SLDPRT, SLDASM, ZAP20, ACD, L5X, zdjęcia, filmy, ZIP i inne potrzebne formaty inżynierskie. Nie ograniczać aplikacji do jednej branży. Pliki dodawane przez wybór lub drag-and-drop, z postępem przesyłania. Lista plików pokazuje nazwę, typ, rozmiar, opis, autora i datę.

Operacje: pobranie, bezpieczny podgląd obsługiwanych formatów, zmiana nazwy/opisu, przeniesienie między uprawnionymi folderami tej samej firmy, usunięcie z potwierdzeniem, przypięcie do zadania. Nie implementować edytorów CAD/PLC; nieobsługiwane formaty pobierać. Notatki tekstowe z tytułem i treścią oraz linki z opisem. Bezpiecznie renderować treść użytkownika.

Pliki fizyczne na trwałym prywatnym wolumenie VPS, metadane i relacje w PostgreSQL. Losowe klucze plików, oryginalna nazwa jako metadane, kontrola ścieżek, rozmiaru, limitów przestrzeni, typu i uprawnień. Nie wykonywać przesłanych plików ani udostępniać katalogu publicznie. Niebezpieczne formaty serwować jako załączniki. Zaplanować skanowanie i bezpieczną obsługę archiwów bez automatycznego rozpakowywania. Autoryzować każde pobranie i podgląd. Obsłużyć nieudany upload i sprzątanie osieroconych plików.

## 9. Firmy, konta i uprawnienia

Zachować model multi-tenant z v1.2: jedna baza PostgreSQL i wspólny schemat z identyfikatorem organizacji. Użytkownik może należeć do wielu firm. Aktywna firma jawnie wybierana i weryfikowana przez backend. Żadne dane ani pliki firmy nie są dostępne dla innej firmy bez autoryzacji.

Publiczna rejestracja wyłączona. Własny model Django User przed pierwszą migracją, logowanie email/hasło, wylogowanie, reset i zmiana hasła, potwierdzenie email, zaproszenia, aktywacja/dezaktywacja. Zaproszenia jednorazowe, losowe, z terminem ważności i hashem tokenu w bazie, powiązane z emailem, firmą i rolą; możliwość unieważnienia. SMTP konfigurowane przez środowisko.

Proponowane uproszczone role: właściciel firmy, administrator firmy, kierownik projektu, edytor, obserwator. Administrator platformy oddzielony od administratora firmy. Członkostwo projektu może ograniczać dostęp. Właściciel/administrator zarządza firmą i członkami, kierownik zarządza przypisanymi projektami, edytor zmienia dozwoloną zawartość, obserwator tylko odczytuje. Szczegółowa macierz uprawnień do zatwierdzenia w etapie 0.

Sesje Django, cookies HttpOnly/Secure/SameSite, CSRF, Argon2, HTTPS, ograniczenie prób logowania, unieważnianie sesji, neutralne błędy. Nie przechowywać tokenów w localStorage. Backend weryfikuje tenant i uprawnienia przy każdym odczycie, zapisie, pobraniu oraz zadaniu AI. Testować dostęp przez obce identyfikatory i niespójne relacje. RLS rozważyć jako dodatkową ochronę, nie zastępstwo autoryzacji.

## 10. Model danych i trwałość

Proponowane encje (ostateczny ERD w etapie 0):

| Encja | Znaczenie |
|---|---|
| User, Organization, OrganizationMembership, OrganizationInvitation | Konta, firmy, role, zaproszenia |
| Project, ProjectMembership | Projekty i dostęp |
| Folder, MapNodePosition | Foldery, kolejność i układ mapy |
| Task, ChecklistItem | Zadania i checklisty |
| Component, FolderComponent | Katalog firmy i pozycje kosztowe folderu |
| PriceHistory | Historia zmian cen |
| PriceUpdateJob, PriceUpdateResult | Ręczne aktualizacje AI i propozycje |
| FileAsset, FileAttachment | Metadane plików i powiązania |
| Note, Link | Notatki i odnośniki |
| UserPreference, AuditLog | Preferencje i historia istotnych operacji |

Klucze obce, ograniczenia tenant-aware, indeksy, transakcje, migracje, daty i autorzy zmian. Utrzymywać spójność firmy między wszystkimi relacjami. PostgreSQL przechowuje wszystkie dane biznesowe, pozycje mapy, statusy, preferencje i wyniki AI. Nie używać pamięci przeglądarki jako trwałego magazynu. Pliki binarne na wolumenie, nie w Git. Archiwizacja projektów i folderów; zasady retencji i trwałego usuwania do ustalenia przed produkcją.

## 11. Stos technologiczny i architektura

- Frontend: Next.js, React, TypeScript strict, Tailwind CSS, shadcn/ui, React Flow. Feature-based, wspólne komponenty, klient API zgodny z OpenAPI.
- Backend: Python, Django, Django REST Framework, ORM, migrations, REST/OpenAPI, Gunicorn.
- PostgreSQL; Redis/Celery dopiero przy funkcji AI, jeśli potrzebne. Brak cyklicznego importu.
- Modular Monolith, pragmatyczne DDD i Clean Architecture. Moduły: accounts/organizations, projects/folders/tasks/map, catalog/costs, files/notes, price_ai. Nie tworzyć mikroserwisów ani zbędnych abstrakcji. Prosty CRUD pozostaje prosty; złożone reguły w usługach/domain/application, nie w widokach i serializerach. Integracje za adapterami, istotne decyzje jako ADR.
- KISS, YAGNI, SOLID, jawne granice modułów, brak cyklicznych zależności. Wersje zależności przypięte i kompatybilne.
- Polski interfejs, Europe/Warsaw, PLN domyślnie, czas w bazie w UTC, lokalizacja prezentacji pl-PL.

## 12. Hosting i wdrożenie VPS

Rozwój lokalny na macOS, środowisko Docker Compose zbliżone do produkcji. Docelowo Linux VPS (Hostinger lub inny dostawca). Nie wymagać Base44, Firebase ani Supabase. Usługi: Caddy (HTTPS/reverse proxy), Next.js, Django/Gunicorn, PostgreSQL, opcjonalnie Redis i Celery Worker w etapie AI. Zewnętrzny dostawca AI i SMTP są konfigurowalnymi integracjami, nie miejscem przechowywania głównych danych.

Osobne konfiguracje dev/prod, Dockerfile, trwałe wolumeny bazy i plików, prywatna sieć, health checks, limity zasobów, logi bez sekretów, sekrety poza Git. Publicznie tylko wymagane porty HTTPS/HTTP oraz zabezpieczony dostęp administracyjny. Nie wystawiać PostgreSQL ani Redis do internetu. Kontrolowane migracje po backupie, nie automatycznie przy starcie każdego kontenera. Monitorować dostępność, dysk, błędy i koszty AI. Domena i rozmiar VPS do ustalenia po testach obciążenia.

## 13. Backup i odtwarzanie

Codzienny skoordynowany backup PostgreSQL i plików, szyfrowane kopie poza głównym VPS, kontrola poprawności, okresowe testy odtwarzania. Udokumentować retencję, RPO/RTO, przywracanie danych, migrację na inny VPS i odtworzenie po awarii. Backup nie może zależeć wyłącznie od dysku produkcyjnego.

## 14. Testy i CI/CD

Pytest/pytest-django, integracja z PostgreSQL, testy API i autoryzacji; Vitest, React Testing Library, Playwright E2E. Ruff, mypy/Pyright, kontrole zależności i bezpieczeństwa (Bandit, pip-audit, frontend audit), kontrola granic modułów. Zachować cele v1.2: backend minimum 80%, złożona logika Domain/Application minimum 90%. Pokrycie nie zastępuje testów zachowania.

Krytyczne scenariusze: izolacja firm, zaproszenia i role, trwałość mapy po restarcie, tworzenie folderów, poprawne liczenie postępu (także puste foldery i archiwizacja), ceny Decimal i waluty, prywatność plików, aktualizacja AI tylko w wybranym folderze, brak linku, błędny produkt, SSRF, prompt injection, odrzucenie i zatwierdzenie ceny, konflikt równoległych zmian, restart workera, backup/restore. Testy AI używają kontrolowanych atrap, nie płatnych wywołań w standardowym CI.

GitHub Actions: lint, typy, testy, bezpieczeństwo, build Docker na PR. Nie scalać zmian z nieudanymi wymaganymi kontrolami. Produkcja wyłącznie z zatwierdzonej wersji; udokumentowany rollback. Każda poprawka błędu z testem regresji.

## 15. Repozytorium i dokumentacja

```text
mems/
  MEMS_MASTER_SPECIFICATION_v2.0.md
  AGENTS.md
  README.md
  .env.example
  .gitignore
  docker-compose.yml
  frontend/
  backend/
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
    PRICE_AI.md
    UX.md
    ADR/
```

Nie śledzić danych użytkowników, wolumenów, sekretów ani rzeczywistych dokumentów w Git.

## 16. Etapy realizacji i kryteria akceptacji

0. Architektura i UX: diagram C4, ERD, model uprawnień, makiety paska i mapy, ADR, plan testów, bezpieczeństwa, plików i AI. Zatwierdzenie przed kodowaniem.
1. Fundament: repozytorium, Docker, frontend, backend, PostgreSQL, CI; lokalny start udokumentowaną komendą.
2. Konta i firmy: logowanie, zaproszenia, przełączanie firmy, role, izolacja potwierdzona testami.
3. Projekty, foldery, zadania i mapa: pełny przepływ tworzenia projektu z folderami, nawigacja, obliczanie postępu, zapamiętanie układu po ponownym zalogowaniu.
4. Pliki, notatki i linki: upload, autoryzowany download, podgląd obsługiwanych formatów, trwałość danych.
5. Katalog i koszty: ponowne użycie części w różnych projektach, ręczne ceny, poprawne sumy i historia.
6. Agent AI: ręczne uruchomienie dla folderu, podgląd propozycji, zatwierdzenie, obsługa błędów i testy bezpieczeństwa. Bez automatycznych harmonogramów.
7. Produkcja: testy E2E, audyt, backup/restore, VPS, domena, HTTPS, monitoring i instrukcja administratora.

## 17. Zasady pracy Codex

Nie generować całej aplikacji jednorazowo. Pracować małymi etapami, analizować AGENTS.md, nie zmieniać stosu bez uzasadnienia i zatwierdzenia. Nie dodawać funkcji spoza zakresu, nie omijać testów, nie przechowywać sekretów w kodzie, nie wykonywać niebezpiecznych operacji produkcyjnych. Dokumentować decyzje, ograniczenia i aktualizować dokumentację. Funkcja ukończona dopiero po implementacji, testach, kontrolach jakości i spełnieniu kryteriów akceptacji.

## 18. Pierwsze zadanie dla Codex

Przeczytaj tę specyfikację jako nadrzędne wymagania, zastępujące v1.2. Przygotuj wyłącznie etap 0: C4, ERD, granice modułów, model danych i uprawnień, projekt UI z mapą React Flow, przepływy tworzenia projektu i folderów, plan przechowywania plików, architekturę ręcznej aktualizacji cen AI z analizą SSRF i prompt injection, strategię testów, strukturę repozytorium, AGENTS.md i dokumentację z rozdziału 15, plan wdrożenia i backupu. Przedstaw ryzyka, alternatywy i decyzje wymagające zatwierdzenia. Nie rozpoczynaj implementacji biznesowej ani wdrożenia produkcyjnego przed akceptacją architektury.

## 19. Decyzje robocze do weryfikacji

W ramach uproszczenia przyjęto jeden poziom folderów, wspólny układ mapy dla projektu, uproszczone role, równe wagi zadań, oddzielne ceny projektowe i katalogowe oraz zatwierdzanie propozycji AI przed zapisem. Szczegółowe limity plików i AI, retencja, macierz uprawnień, konfiguracja SMTP, model AI i rozmiar VPS pozostają do ustalenia. Nie gwarantować skutecznego odczytu ceny z każdej strony. Nie przywracać usuniętych modułów bez zgody użytkownika.
