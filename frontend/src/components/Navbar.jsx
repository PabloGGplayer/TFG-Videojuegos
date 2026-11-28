import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

function Navbar() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const canManageCompany = user?.rol === 'superadmin' || user?.rol === 'admin_empresa';

  return (
    <nav style={{ display: 'flex', gap: '1.5rem', padding: '1rem 2rem', background: '#1e293b', color: '#fff', alignItems: 'center' }}>
      <strong>Plataforma B2B TFG</strong>
      <Link to="/dashboard" style={{ color: '#e2e8f0', textDecoration: 'none' }}>Panel & Analítica</Link>
      <Link to="/catalogo" style={{ color: '#e2e8f0', textDecoration: 'none' }}>Catálogo de Juegos</Link>
      {canManageCompany && (
        <Link to="/empresa" style={{ color: '#e2e8f0', textDecoration: 'none' }}>Gestión de Empresa</Link>
      )}
      <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: '1rem' }}>
        {user && (
          <span style={{ fontSize: '0.9rem', color: '#cbd5e1' }}>
            {user.nombre} ({user.rol})
          </span>
        )}
        <button
          onClick={handleLogout}
          style={{ padding: '0.4rem 0.8rem', cursor: 'pointer', background: '#ef4444', color: '#fff', border: 'none', borderRadius: '4px' }}
        >
          Cerrar sesión
        </button>
      </div>
    </nav>
  );
}

export default Navbar;