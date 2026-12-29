package quota

import (
	"encoding/json"
	"io"
	"net/http"
	"strconv"
)

// Server 把 Service 暴露成 HTTP。错误体统一为 {"code","reason"}。
type Server struct {
	svc *Service
	mux *http.ServeMux
}

func NewRouter(svc *Service) http.Handler {
	s := &Server{svc: svc}
	m := http.NewServeMux()
	m.HandleFunc("GET /health", s.health)
	m.HandleFunc("POST /v1/accounts", s.createAccount)
	m.HandleFunc("GET /v1/accounts/{account_id}", s.getAccount)
	m.HandleFunc("POST /v1/credit", s.credit)
	m.HandleFunc("POST /v1/charge", s.charge)
	m.HandleFunc("GET /v1/ledger", s.ledger)
	m.HandleFunc("POST /v1/admin/clock", s.setClock)
	registerFeatureRoutes(m, s)
	m.HandleFunc("/", s.notFound)
	s.mux = m
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	s.mux.ServeHTTP(w, r)
}

func writeJSON(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body)
}

func writeErr(w http.ResponseWriter, e *APIError) { writeJSON(w, e.Status, e) }

func decode(r *http.Request, v any) *APIError {
	dec := json.NewDecoder(io.LimitReader(r.Body, 1<<20))
	if err := dec.Decode(v); err != nil {
		return badArg("invalid JSON body")
	}
	return nil
}

func idemKey(r *http.Request) (string, *APIError) {
	k := r.Header.Get("Idempotency-Key")
	if len(k) > 64 {
		return "", badArg("Idempotency-Key must be <= 64 chars")
	}
	return k, nil
}

func (s *Server) health(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, 200, map[string]any{"status": "ok"})
}

func (s *Server) notFound(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, 404, map[string]any{"code": "NOT_FOUND", "reason": "no such route: " + r.URL.Path})
}

func (s *Server) setClock(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Now int64 `json:"now"`
	}
	if e := decode(r, &req); e != nil {
		writeErr(w, e)
		return
	}
	if req.Now <= 0 {
		writeErr(w, badArg("now must be a positive unix timestamp"))
		return
	}
	s.svc.st.SetClock(req.Now)
	writeJSON(w, 200, map[string]any{"now": req.Now})
}

func (s *Server) createAccount(w http.ResponseWriter, r *http.Request) {
	var req AccountReq
	if e := decode(r, &req); e != nil {
		writeErr(w, e)
		return
	}
	out, aerr := s.svc.CreateAccount(req)
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, 201, out)
}

func (s *Server) getAccount(w http.ResponseWriter, r *http.Request) {
	out, aerr := s.svc.GetAccount(r.PathValue("account_id"))
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, 200, out)
}

func (s *Server) credit(w http.ResponseWriter, r *http.Request) {
	key, ke := idemKey(r)
	if ke != nil {
		writeErr(w, ke)
		return
	}
	var req ChargeReq
	if e := decode(r, &req); e != nil {
		writeErr(w, e)
		return
	}
	fp := fingerprint("credit", req.AccountID, itoa(req.Units), req.Ref)
	status, body, aerr := s.svc.WithIdem(key, fp, func() (int, any, *APIError) {
		e, err := s.svc.Credit(req.AccountID, req.Units, req.Ref)
		if err != nil {
			return 0, nil, err
		}
		return 201, e, nil
	})
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, status, body)
}

func (s *Server) charge(w http.ResponseWriter, r *http.Request) {
	key, ke := idemKey(r)
	if ke != nil {
		writeErr(w, ke)
		return
	}
	var req ChargeReq
	if e := decode(r, &req); e != nil {
		writeErr(w, e)
		return
	}
	fp := fingerprint("charge", req.AccountID, itoa(req.Units), req.Ref)
	status, body, aerr := s.svc.WithIdem(key, fp, func() (int, any, *APIError) {
		e, err := s.svc.Charge(req.AccountID, req.Units, req.Ref)
		if err != nil {
			return 0, nil, err
		}
		return 201, e, nil
	})
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, status, body)
}

func (s *Server) ledger(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	page, pageSize := 1, 10
	if v := q.Get("page"); v != "" {
		n, err := strconv.Atoi(v)
		if err != nil {
			writeErr(w, &APIError{Status: 400, Code: "INVALID_PAGINATION", Reason: "page is not an integer"})
			return
		}
		page = n
	}
	if v := q.Get("page_size"); v != "" {
		n, err := strconv.Atoi(v)
		if err != nil {
			writeErr(w, &APIError{Status: 400, Code: "INVALID_PAGINATION", Reason: "page_size is not an integer"})
			return
		}
		pageSize = n
	}
	out, aerr := s.svc.ListLedger(LedgerQuery{
		AccountID: q.Get("account_id"),
		Type:      q.Get("type"),
		Page:      page,
		PageSize:  pageSize,
	})
	if aerr != nil {
		writeErr(w, aerr)
		return
	}
	writeJSON(w, 200, out)
}
