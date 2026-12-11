import { Navigate, NavLink, Route, Routes } from 'react-router'
import SourcesPage from './pages/SourcesPage'

function App() {
  return (
    <>
      <header>
        <h1>Semantic Hub</h1>
        <nav>
          <NavLink to="/sources">Sources</NavLink>
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Navigate to="/sources" replace />} />
          <Route path="/sources" element={<SourcesPage />} />
        </Routes>
      </main>
    </>
  )
}

export default App