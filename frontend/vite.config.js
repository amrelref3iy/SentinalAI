import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const projectRoot = fileURLToPath(new URL('../', import.meta.url));
const sampleFiles = new Map([
  ['/__samples/normal_test.csv', resolve(projectRoot, 'tests/test_data/normal_test.csv')],
  ['/__samples/attack_test.csv', resolve(projectRoot, 'tests/test_data/attack_test.csv')],
]);

function testSampleFiles() {
  return {
    name: 'xids-test-sample-files',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const pathname = new URL(req.url || '/', 'http://localhost').pathname;
        const filePath = sampleFiles.get(pathname);
        if (req.method !== 'GET' || !pathname.startsWith('/__samples/')) return next();
        if (!filePath) {
          res.statusCode = 404;
          res.end('Sample file not found');
          return;
        }
        try {
          const content = readFileSync(filePath);
          res.statusCode = 200;
          res.setHeader('Content-Type', 'text/csv; charset=utf-8');
          res.setHeader('Content-Length', content.length);
          res.setHeader('Cache-Control', 'no-store');
          res.end(content);
        } catch {
          res.statusCode = 404;
          res.end('Sample file unavailable');
        }
      });
    },
  };
}

export default defineConfig({
  plugins: [testSampleFiles(), react()],
  server: {
    proxy: {
      '/health': 'http://127.0.0.1:8000',
      '/predict': 'http://127.0.0.1:8000',
    },
  },
});
