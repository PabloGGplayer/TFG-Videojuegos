import { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import './CompanyAdminPage.css';

function CompanyAdminPage() {
  const { user, token } = useAuth();
  const [empresas, setEmpresas] = useState([]);
  const [selectedEmpresaId, setSelectedEmpresaId] = useState(user?.empresa_id ?? null);
  const [resumen, setResumen] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const [nombre, setNombre] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rol, setRol] = useState('trabajador');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (user?.rol === 'superadmin' && !user?.empresa_id) {
      fetch('http://127.0.0.1:8000/empresas/', {
        headers: { Authorization: `Bearer ${token}` },
      })
        .then((res) => res.json())
        .then((data) => {
          setEmpresas(data);
          if (data.length > 0) {
            setSelectedEmpresaId(data[0].id);
          } else {
            setLoading(false);
          }
        })
        .catch(() => {
          setError('No se pudieron cargar las empresas registradas.');
          setLoading(false);
        });
    } else if (user?.empresa_id) {
      setSelectedEmpresaId(user.empresa_id);
    }
  }, [user, token]);

  const cargarResumen = useCallback(async () => {
    if (!selectedEmpresaId || !token) return;

    try {
      setLoading(true);
      setError('');
      const response = await fetch(`http://127.0.0.1:8000/empresas/${selectedEmpresaId}/resumen`, {
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || 'Error al obtener los datos de la empresa');
      }

      setResumen(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [selectedEmpresaId, token]);

  useEffect(() => {
    cargarResumen();
  }, [cargarResumen]);

  const handleCrearUsuario = async (e) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');
    setSubmitting(true);

    try {
      const response = await fetch(`http://127.0.0.1:8000/empresas/${selectedEmpresaId}/usuarios`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ nombre, email, password, rol }),
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || 'No se pudo dar de alta al usuario');
      }

      setNombre('');
      setEmail('');
      setPassword('');
      setRol('trabajador');
      setSuccessMsg(`Usuario ${data.nombre} añadido correctamente.`);
      await cargarResumen();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleEliminarUsuario = async (usuarioId, usuarioNombre) => {
    setError('');
    setSuccessMsg('');

    try {
      const response = await fetch(
        `http://127.0.0.1:8000/empresas/${selectedEmpresaId}/usuarios/${usuarioId}`,
        {
          method: 'DELETE',
          headers: {
            Authorization: `Bearer ${token}`,
          },
        }
      );

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || 'No se pudo eliminar el usuario');
      }

      setSuccessMsg(`${usuarioNombre} eliminado y licencia liberada.`);
      await cargarResumen();
    } catch (err) {
      setError(err.message);
    }
  };

  if (loading && !resumen) {
    return <div className="company-page">Cargando gestión de empresa...</div>;
  }

  const porcentajeUso =
    resumen && resumen.limite_licencias > 0
      ? Math.min(100, Math.round((resumen.licencias_ocupadas / resumen.limite_licencias) * 100))
      : 0;

  const cupoCompleto = resumen ? resumen.licencias_disponibles <= 0 : true;

  return (
    <div className="company-page">
      <div className="company-header">
        <div>
          <h1>{resumen ? resumen.nombre : 'Gestión de Empresa'}</h1>
          <p className="company-subtitle">Administración de plantilla y control de licencias activas</p>
        </div>

        {user?.rol === 'superadmin' && empresas.length > 0 && (
          <div className="company-selector">
            <label htmlFor="empresa-select">Empresa:</label>
            <select
              id="empresa-select"
              value={selectedEmpresaId || ''}
              onChange={(e) => setSelectedEmpresaId(Number(e.target.value))}
            >
              {empresas.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.nombre}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && <div className="alert-error">{error}</div>}
      {successMsg && <div className="alert-success">{successMsg}</div>}

      {resumen && (
        <>
          <div className="license-card">
            <div className="license-top">
              <span className="plan-badge">Plan {resumen.plan}</span>
              <span className="license-stats">
                <strong>{resumen.licencias_ocupadas}</strong> de <strong>{resumen.limite_licencias}</strong> licencias ocupadas
                {' · '}
                {resumen.licencias_disponibles} disponibles
              </span>
            </div>
            <div className="progress-track">
              <div
                className={`progress-fill ${cupoCompleto ? 'full' : ''}`}
                style={{ width: `${porcentajeUso}%` }}
              />
            </div>
          </div>

          <div className="company-grid">
            <div className="panel-card">
              <h2>Miembros de la organización</h2>
              <table className="employees-table">
                <thead>
                  <tr>
                    <th>Nombre</th>
                    <th>Correo</th>
                    <th>Rol</th>
                    <th>Acciones</th>
                  </tr>
                </thead>
                <tbody>
                  {resumen.usuarios.map((miembro) => (
                    <tr key={miembro.id}>
                      <td>{miembro.nombre}</td>
                      <td>{miembro.email}</td>
                      <td>
                        <span className={`role-pill ${miembro.rol === 'admin_empresa' ? 'admin' : ''}`}>
                          {miembro.rol}
                        </span>
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn-delete"
                          disabled={miembro.id === user?.id}
                          title={miembro.id === user?.id ? 'No puedes eliminar tu propio usuario' : 'Revocar acceso'}
                          onClick={() => handleEliminarUsuario(miembro.id, miembro.nombre)}
                        >
                          Eliminar
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="panel-card">
              <h2>Añadir empleado</h2>
              <form className="add-user-form" onSubmit={handleCrearUsuario}>
                <div className="field-group">
                  <label htmlFor="emp-nombre">Nombre completo</label>
                  <input
                    id="emp-nombre"
                    type="text"
                    placeholder="Ej. Laura Gómez"
                    value={nombre}
                    onChange={(e) => setNombre(e.target.value)}
                    required
                  />
                </div>

                <div className="field-group">
                  <label htmlFor="emp-email">Correo corporativo</label>
                  <input
                    id="emp-email"
                    type="email"
                    placeholder="laura@miempresa.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>

                <div className="field-group">
                  <label htmlFor="emp-pass">Contraseña inicial</label>
                  <input
                    id="emp-pass"
                    type="password"
                    placeholder="••••••••"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>

                <div className="field-group">
                  <label htmlFor="emp-rol">Rol en la plataforma</label>
                  <select id="emp-rol" value={rol} onChange={(e) => setRol(e.target.value)}>
                    <option value="trabajador">Trabajador</option>
                    <option value="admin_empresa">Administrador de empresa</option>
                  </select>
                </div>

                <button type="submit" className="btn-primary" disabled={submitting || cupoCompleto}>
                  {cupoCompleto
                    ? 'Cupo de licencias completo'
                    : submitting
                      ? 'Añadiendo...'
                      : 'Dar de alta'}
                </button>
              </form>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export default CompanyAdminPage;