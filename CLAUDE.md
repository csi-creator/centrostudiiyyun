# Sito del Centro Studi Iyyun

Sito statico (Astro) che ha sostituito il vecchio WordPress di centrostudiiyyun.net.
Chi lo gestisce non è un programmatore: spiega in italiano semplice cosa hai cambiato.

## Dove sta cosa
- `src/content/pagine/*.md`: una pagina per file. Il nome del file è l'indirizzo (`chi-siamo.md` → `/chi-siamo/`).
  - Frontmatter: `title`, `header` (immagine del banner), `parent` (solo informativo), `pdfs` (id da `src/data/pdf.json`, oppure `["*"]` per tutti), `elenco` (`articoli` o `mappa`), `bozza: true` per nascondere la pagina.
- `src/content/articoli/*.md`: articoli del blog (`title`, `date`, `categorie`, `immagine`) → `/articoli/<nome>/`.
- `src/data/menu.json`: voci del menu e sottomenu. Una pagina nuova non compare nel menu finché non la aggiungi qui.
- `src/data/home.json`: tutti i testi della pagina iniziale.
- `src/data/sito.json`: titolo, motto, logo, citazione del footer.
- `src/data/pdf.json`: catalogo dei PDF. **I PDF NON stanno nel repository e non vanno caricati da nessuna parte senza conferma esplicita del proprietario** (licenze da verificare). Una voce compare sul sito solo se il suo campo `url` è compilato con un link esterno (es. Google Drive con accesso "chiunque abbia il link"). Con `url` vuoto la scheda resta nascosta.
- `public/img/`: immagini. Tienile sotto i 500 KB (ridimensiona a circa 1600 px di larghezza).
- `src/styles/global.css`: colori e stile (variabili in `:root`). `src/layouts/Base.astro`: header, menu e footer.

## Regole
- Nei .md i blocchi HTML importati da WordPress (`wp-block-*`, `<span style="color:...">`) sono voluti: conservali.
- Non aggiungere file pesanti al repository (PDF, video, archivi): vanno su un servizio esterno e si collegano con un link.
- Non inserire mai password o chiavi nel repository.
- Prima di fare commit: `npm run build` deve completare senza errori.
- Pubblicazione: commit e push su `main`. Cloudflare Pages ricostruisce il sito da solo in 1-2 minuti.

## Comandi
- `npm install` (la prima volta), `npm run dev` (anteprima su http://localhost:4321), `npm run build`.
- `scripts/import_wordpress.py` è servito solo per la migrazione iniziale: non rilanciarlo, sovrascriverebbe le pagine.
