import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import MatchPage from './pages/MatchPage';
import UploadPage from './pages/UploadPage';
import BrowsePage from './pages/BrowsePage';
import ExportPage from './pages/ExportPage';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<MatchPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/browse" element={<BrowsePage />} />
          <Route path="/export" element={<ExportPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App
