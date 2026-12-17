# 0017 — Trwałe usuwanie komponentu

Administrator firmy może trwale usunąć komponent z katalogu, także zarchiwizowany.
Operacja usuwa jego historię cen, ruchy magazynowe i wcześniej usunięte pozycje
folderów wraz z ich historią cen. Zdarzenie usunięcia pozostaje w audycie firmy.

Aktywne pozycje folderów blokują usunięcie. Administrator może usunąć je
z folderów lub zarchiwizować komponent w katalogu. Operacja jest nieodwracalna
i wymaga potwierdzenia w interfejsie. Kopie zapasowe zachowują dane zgodnie
z polityką retencji.

Usuwanie odbywa się w jednej transakcji z kontrolą aktywnej firmy i powiązań.
