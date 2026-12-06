import react from 'eslint-plugin-react';

export default [
  { ignores: ['dist/**', 'test-results/**', 'playwright-report/**'] },
  {
    files: ['src/**/*.{js,jsx}'],
    languageOptions: {
      ecmaVersion: 'latest',
      parserOptions: { ecmaFeatures: { jsx: true } },
      globals: Object.fromEntries(['document', 'window', 'navigator', 'URL', 'URLSearchParams',
        'FormData', 'AbortController', 'fetch', 'setTimeout', 'clearTimeout'].map((name) => [name, 'readonly'])),
    },
    plugins: { react },
    rules: {
      'no-undef': 'error',
      'no-unused-vars': ['error', { argsIgnorePattern: '^_' }],
      'react/jsx-uses-vars': 'error',
      'react/jsx-key': 'error',
    },
  },
];
