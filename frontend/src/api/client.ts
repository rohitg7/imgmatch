import axios from 'axios';

const API_KEY = 'test-key-123';

const client = axios.create({
  baseURL: '/api/v1',
  headers: {
    'X-API-Key': API_KEY,
  },
});

export default client;
