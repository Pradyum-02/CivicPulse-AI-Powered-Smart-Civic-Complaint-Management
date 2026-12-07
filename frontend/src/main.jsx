import { createRoot } from 'react-dom/client';
import App from './App';
import 'leaflet/dist/leaflet.css';
import './style.css';
import './civic.css';
import './motion.css';

createRoot(document.getElementById('root')).render(<App />);
