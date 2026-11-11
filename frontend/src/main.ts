import './styles.css';
import {mountOverlay} from './overlay';
import {mountDashboard} from './dashboard';

const root = document.querySelector<HTMLElement>('#app')!;
const fragment = new URLSearchParams(location.hash.slice(1));
const overlay = ['/overlay', '/overlay.html'].includes(location.pathname);
const key = overlay ? 'lyricflow-overlay-token' : 'lyricflow-token';
const token = fragment.get('token') || sessionStorage.getItem(key) || '';
if (token) {sessionStorage.setItem(key, token); history.replaceState(null, '', location.pathname + location.search);}
if (overlay) mountOverlay(root, token); else mountDashboard(root, token);
