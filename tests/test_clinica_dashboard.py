"""
Regressão: o dashboard da Clínica caía com 500 ("can't compare offset-naive and
offset-aware datetimes") assim que existia uma sessão, porque o banco devolve
DATETIME sem fuso e o código compara com datas UTC com fuso. Roda em sqlite.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import app.models  # noqa: F401 — registra todos os models
from app.database import Base, engine, SessionLocal
from app.models.user import UserRole


def test_dashboard_com_sessao_nao_quebra_por_datetime_sem_fuso():
    Base.metadata.create_all(bind=engine)
    from app.models.clinica_core import Paciente, StatusPaciente
    from app.models.clinica_terapia import Sessao, Especialidade
    from app.api.routes.clinica_dashboard import dashboard

    ESCOLA = 987654  # tenant isolado deste teste
    db = SessionLocal()
    ids = {}
    try:
        p = Paciente(escola_id=ESCOLA, nome="Dash Teste", status=StatusPaciente.ATIVO)
        db.add(p)
        db.commit()
        ids["p"] = p.id
        # sessao ha 30 dias: dispara o alerta "sem sessao" e a comparacao de datas
        s = Sessao(escola_id=ESCOLA, paciente_id=p.id, profissional_id=1,
                   especialidade=Especialidade.PSICOLOGIA_ABA,
                   data_sessao=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30))
        db.add(s)
        db.commit()
        ids["s"] = s.id

        user = SimpleNamespace(role=UserRole.ADMIN, escola_id=ESCOLA)
        r = dashboard(db=db, current_user=user)

        assert r["kpis"]["pacientes_total"] == 1
        assert any(a["tipo"] == "SEM_SESSAO" for a in r["alertas"])
    finally:
        if "s" in ids:
            db.query(Sessao).filter(Sessao.id == ids["s"]).delete()
        if "p" in ids:
            db.query(Paciente).filter(Paciente.id == ids["p"]).delete()
        db.commit()
        db.close()
