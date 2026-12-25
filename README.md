# DropWheel

Tragi un fișier, apeși **Shift** și îi dai drumul pe o felie a roții: se convertește sau se modifică pe loc. Interfața e în engleză.

## Ce face
- **Imagini, video, audio, PDF și ZIP:** conversie în alt format (inelul din interior) și acțiuni rapide (inelul din exterior).
- Rezultatul se salvează lângă fișierul original. Originalul nu se modifică niciodată.
- Rulează lângă ceas și pornește odată cu Windows.

## Cum se folosește
1. Începe să tragi unul sau mai multe fișiere.
2. Apasă **Shift**. Apare roata.
3. Dă drumul fișierelor pe felia dorită.

## Instalare
1. Deschide **Releases** (în dreapta paginii) și descarcă `DropWheel-Setup-….exe`.
2. Pornește fișierul. Dacă Windows arată „Windows protected your PC”, apasă **More info → Run anyway**. Mesajul apare fiindcă programul nu are semnătură digitală plătită.
3. Urmează pașii și deschide programul din meniul Start.

## Actualizări
La pornire, programul verifică dacă există o versiune nouă și întreabă: **Actualizează acum** sau **Mai târziu**. Merge numai după ce depozitul este public, pentru că un depozit privat nu poate fi citit fără cont.

## Versiune nouă
1. Mărește versiunea în `dropwheel.pyw` și scrie noutățile în `NOUTATI.md`.
2. Trimite modificarea pe `main`. GitHub Actions construiește installerul, îl probează și creează singur release-ul.

## Licență
DropWheel conține PyMuPDF, deci se distribuie sub **GNU AGPL v3**. Celelalte componente sunt în `NOTICE.txt`.
