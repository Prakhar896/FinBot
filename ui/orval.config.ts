import { defineConfig } from 'orval';

export default defineConfig({
    api: {
        input: './openapi.json',
        output: {
            mode: 'tags-split',
            target: './src/api/generated',
            client: 'axios',
            clean: true,
            override: {
                mutator: {
                    path: './src/utils/networking.ts',
                    name: 'customInstance',
                },
            },
            // prettier: true,
        }
    },
});
