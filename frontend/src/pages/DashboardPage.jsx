import { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import './DashboardPage.css';

function DashboardPage() {
  const { user, token } = useAuth();
  const [iframeUrl, setIframeUrl] = useState('');
  const [esGlobal, setEsGlobal] = useState(false);
  const [empresas, setEmpresas] = useState([]);
  const [selectedEmpresaId, setSelectedEmpresaId] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Si es superadmin, cargamos el catálogo de estudios para el selector superior
  useEffect(() => {
    if (!token || user?.rol !== 'superadmin') return;

    const fetchEmpresas = async () => {
      try {
        const response = await fetch('http://127.0.0.1:8000/empresas/', {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (response.ok) {
          const data = await response.json();
          setEmpresas(data);
        }
      } catch (err) {
        console.error('Error al cargar listado de empresas:', err);
      }
    };

    fetchEmpresas();
  }, [token, user]);

  // Solicitamos al backend el token JWT firmado para el iframe de Metabase
  useEffect(() => {
    if (!token || !user) return;

    const fetchMetabaseEmbed = async () => {
      try {
        setLoading(true);
        setError('');

        const query =
          user.rol === 'superadmin' && selectedEmpresaId
            ? `?empresa_id=${selectedEmpresaId}`
            : '';

        const response = await fetch(
          `http://127.0.0.1:8000/analytics/metabase-token${query}`,
          {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          }
        );

        if (!response.ok) {
          const errData = await response.json();
          throw new Error(errData.detail || 'No se pudo cargar el cuadro de mando');
        }

        const data = await response.json();
        setIframeUrl(data.iframe_url);
        setEsGlobal(data.es_global);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchMetabaseEmbed();
  }, [token, user, selectedEmpresaId]);

  return (
    <div className="dashboard-container">
      <div className="dashboard-header">
        <div>
          <h1 className="dashboard-title">Analítica de Uso Corporativo</h1>
          <p className="dashboard-subtitle">
            {user?.rol === 'superadmin'
              ? 'Supervisión global de sesiones, horas jugadas y rendimiento del catálogo'
              : 'Métricas exclusivas de actividad y consumo de tu estudio'}
          </p>
        </div>

        <div className="dashboard-controls">
          <span className="dashboard-badge">
            {esGlobal ? 'Vista Global' : 'Aislamiento por Empresa'}
          </span>

          {user?.rol === 'superadmin' && (
            <select
              aria-label="Filtrar estudio"
              className="dashboard-select"
              value={selectedEmpresaId}
              onChange={(e) => setSelectedEmpresaId(e.target.value)}
            >
              <option value="">Todas las empresas (Global)</option>
              {empresas.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.nombre}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {loading && <div className="dashboard-status">Cargando cuadro de mando...</div>}

      {error && <div className="dashboard-error">{error}</div>}

      {!loading && !error && iframeUrl && (
        <div className="dashboard-iframe-wrapper">
          <iframe
            src={iframeUrl}
            title="Panel Analítico Metabase"
            className="dashboard-iframe"
          />
        </div>
      )}
    </div>
  );
}

export default DashboardPage;