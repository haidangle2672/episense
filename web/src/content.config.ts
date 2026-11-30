import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

const news = defineCollection({
    loader: glob({ pattern: '**/*.md', base: './src/content/news' }),
    schema: z.object({
        title: z.string(),
        description: z.string().max(200),
        date: z.coerce.date(),
        draft: z.boolean().default(false), // draft: true thì không hiện công khai
    }),
});

export const collections = { news };