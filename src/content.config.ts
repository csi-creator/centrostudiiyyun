import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

const pagine = defineCollection({
  loader: glob({ pattern: '*.md', base: './src/content/pagine' }),
  schema: z.object({
    title: z.string(),
    parent: z.string().optional(),
    header: z.string().optional(),
    immagine: z.string().optional(),
    // id dei PDF da mostrare in fondo alla pagina (vedi src/data/pdf.json); "*" = tutti
    pdfs: z.array(z.string()).optional(),
    // speciali: "articoli" = elenco articoli del blog, "mappa" = mappa del sito
    elenco: z.enum(['articoli', 'mappa']).optional(),
    bozza: z.boolean().optional(),
  }),
});

const articoli = defineCollection({
  loader: glob({ pattern: '*.md', base: './src/content/articoli' }),
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    categorie: z.array(z.string()).optional(),
    header: z.string().optional(),
    immagine: z.string().optional(),
    bozza: z.boolean().optional(),
  }),
});

export const collections = { pagine, articoli };
