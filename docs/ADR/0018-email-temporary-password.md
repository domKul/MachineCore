# 0018 — Wiadomość przy tworzeniu konta

Administrator platformy tworzący konto w firmie podaje adres i rolę.
System generuje losowe hasło tymczasowe i wysyła je wraz z linkiem do logowania.
Pierwsze logowanie wymaga ustawienia własnego hasła. Hasło jest przechowywane
w bazie wyłącznie jako hash. Nie trafia do audytu ani odpowiedzi API.

Wiadomość zawiera hasło na wyraźne życzenie właściciela produktu. Dostęp do
skrzynki odbiorcy lub treści wiadomości może ujawnić hasło przed jego zmianą.
Wysyłka następuje w transakcji tworzenia konta. Błąd SMTP powoduje wycofanie
zapisu i pozwala ponowić próbę. Przy awarii zatwierdzania po przyjęciu wiadomości
przez SMTP odbiorca może otrzymać wiadomość o nieutworzonym koncie.
Backend konsolowy jest blokowany dla tego procesu, aby hasła nie trafiały do logów.
