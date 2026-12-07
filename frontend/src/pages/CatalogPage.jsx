import { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import './CatalogPage.css';

function CatalogPage() {
  const { user, token } = useAuth();
  const [juegos, setJuegos] = useState([]);
  const [sesiones, setSesiones] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const [activeGame, setActiveGame] = useState(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const [titulo, setTitulo] = useState('');
  const [descripcion, setDescripcion] = useState('');
  const [categoria, setCategoria] = useState('Team Building');

  const cargarDatos = useCallback(async () => {
    if (!token) return;
    try {
      setLoading(true);
      setError('');
      const [resJuegos, resSesiones] = await Promise.all([
        fetch('http://127.0.0.1:8000/juegos/', {
          headers: { Authorization: `Bearer ${token}` },
        }),
        fetch('http://127.0.0.1:8000/sesiones/mis-sesiones', {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ]);

      const dataJuegos = await resJuegos.json();
      if (!resJuegos.ok) {
        throw new Error(dataJuegos.detail || 'No tienes acceso al catálogo');
      }

      const dataSesiones = await resSesiones.json();
      setJuegos(dataJuegos);
      setSesiones(resSesiones.ok ? dataSesiones : []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    cargarDatos();
  }, [cargarDatos]);

  useEffect(() => {
    if (!activeGame) return;
    const interval = setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => clearInterval(interval);
  }, [activeGame]);

  const iniciarPartida = (juego) => {
    setError('');
    setSuccessMsg('');
    setActiveGame(juego);
    setElapsedSeconds(0);
  };

  const finalizarPartida = async (minutosForzados = null) => {
    if (!activeGame) return;
    const minutos = minutosForzados ?? Math.max(1, Math.round(elapsedSeconds / 60));
    const puntuacion = minutos * 50 + Math.floor(Math.random() * 100);

    try {
      setError('');
      const response = await fetch('http://127.0.0.1:8000/sesiones/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          juego_id: activeGame.id,
          duracion_minutos: minutos,
          puntuacion,
        }),
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || 'No se pudo registrar la sesión');
      }

      setSuccessMsg(
        `Sesión en "${activeGame.titulo}" registrada (${minutos} min · ${puntuacion} pts).`
      );
      setActiveGame(null);
      setElapsedSeconds(0);
      await cargarDatos();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCrearJuego = async (e) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');

    try {
      const response = await fetch('http://127.0.0.1:8000/juegos/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          titulo,
          descripcion,
          categoria,
        }),
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || 'No se pudo crear el juego');
      }

      setTitulo('');
      setDescripcion('');
      setCategoria('Team Building');
      setSuccessMsg(`Juego "${data.titulo}" publicado en el catálogo.`);
      await cargarDatos();
    } catch (err) {
      setError(err.message);
    }
  };

  const formatTimer = (totalSec) => {
    const mins = String(Math.floor(totalSec / 60)).padStart(2, '0');
    const secs = String(totalSec % 60).padStart(2, '0');
    return `${mins}:${secs}`;
  };

  if (loading) {
    return <div className="catalog-page">Cargando catálogo de juegos...</div>;
  }

  return (
    <div className="catalog-page">
      <div className="catalog-header">
        <div>
          <h1>Catálogo de Juegos</h1>
          <p className="catalog-subtitle">
            Acceso ilimitado a todos los títulos incluidos en la suscripción de tu empresa
          </p>
        </div>
      </div>

      {error && <div className="alert-error">{error}</div>}
      {successMsg && <div className="alert-success">{successMsg}</div>}

      {activeGame && (
        <div className="active-session-banner">
          <div>
            <strong>Sesión activa: {activeGame.titulo}</strong>
            <div className="session-timer">Tiempo transcurrido: {formatTimer(elapsedSeconds)}</div>
          </div>
          <div className="session-actions">
            <button type="button" className="btn-finish" onClick={() => finalizarPartida()}>
              Finalizar y guardar
            </button>
            <button type="button" className="btn-simulate" onClick={() => finalizarPartida(20)}>
              Simular 20 min y guardar
            </button>
          </div>
        </div>
      )}

      {user?.rol === 'superadmin' && (
        <div className="admin-game-box">
          <h3>Añadir nuevo juego al catálogo (Superadmin)</h3>
          <form className="admin-game-form" onSubmit={handleCrearJuego}>
            <input
              type="text"
              placeholder="Título del juego"
              value={titulo}
              onChange={(e) => setTitulo(e.target.value)}
              required
            />
            <input
              type="text"
              placeholder="Descripción breve"
              value={descripcion}
              onChange={(e) => setDescripcion(e.target.value)}
            />
            <select
              value={categoria}
              onChange={(e) => setCategoria(e.target.value)}
              style={{ padding: '0.5rem 0.75rem', border: '1px solid #cbd5e1', borderRadius: '6px' }}
            >
              <option value="Team Building">Team Building</option>
              <option value="Estrategia">Estrategia</option>
              <option value="Simulación">Simulación</option>
              <option value="Habilidades Blandas">Habilidades Blandas</option>
            </select>
            <button type="submit" className="btn-simulate">
              Publicar juego
            </button>
          </form>
        </div>
      )}

      {!error && juegos.length === 0 ? (
        <p>No hay juegos publicados en el catálogo todavía.</p>
      ) : (
        <div className="games-grid">
          {juegos.map((juego) => (
            <div key={juego.id} className="game-card">
              <div>
                <div className="game-card-top">
                  <h3>{juego.titulo}</h3>
                  <span className="price-tag">{juego.categoria}</span>
                </div>
                <p className="game-desc">
                  {juego.descripcion || 'Experiencia interactiva incluida en la suscripción corporativa.'}
                </p>
              </div>
              <button
                type="button"
                className="btn-play"
                disabled={Boolean(activeGame)}
                onClick={() => iniciarPartida(juego)}
              >
                {activeGame?.id === juego.id ? 'En curso...' : 'Jugar ahora'}
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="history-card">
        <h2>Mis últimas sesiones registradas</h2>
        {sesiones.length === 0 ? (
          <p style={{ color: '#64748b', margin: 0 }}>
            Aún no has registrado ninguna partida. Inicia un juego arriba para generar telemetría.
          </p>
        ) : (
          <table className="history-table">
            <thead>
              <tr>
                <th>Juego</th>
                <th>Duración</th>
                <th>Puntuación</th>
                <th>Fecha</th>
              </tr>
            </thead>
            <tbody>
              {sesiones.map((s) => (
                <tr key={s.id}>
                  <td>{s.juego ? s.juego.titulo : `Juego #${s.juego_id}`}</td>
                  <td>{s.duracion_minutos} min</td>
                  <td>{s.puntuacion} pts</td>
                  <td>{new Date(s.fecha_inicio).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

export default CatalogPage;