import { useState } from "react";
import { Badge, Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { InboundFile, OutboundFile } from "../../api/types";
import { useApi, useAuth } from "../../auth";

/** Simulated DTCC/NSCC exchange (PD-10, PD-26): no network calls. The platform operator runs the transmission
 * batch and imports reject files; a distributor sees its own outbound files. */
export function TransmissionPage() {
  const api = useApi();
  const { can } = useAuth();
  const operator = can("platform.operate");
  const outbound = useLoad(() => api.outboundFiles(), [api]);
  const inbound = useLoad(() => (operator ? api.inboundFiles() : Promise.resolve([] as InboundFile[])), [api, operator]);
  const action = useAction();
  const [lastRun, setLastRun] = useState<string | null>(null);
  const [selected, setSelected] = useState<OutboundFile | null>(null);
  const [imported, setImported] = useState<InboundFile | null>(null);

  const run = () =>
    action.run(async () => {
      const r = await api.runTransmission();
      setLastRun(
        r.transmitted
          ? `${r.transmitted} case(s) transmitted in ${r.files.length} file(s).`
          : "Nothing to transmit: no case is waiting as Submitted.",
      );
      await outbound.reload();
    });
  const open = (f: OutboundFile) => action.run(async () => setSelected(await api.outboundFile(f.id)));
  const upload = (file: File) =>
    action.run(async () => {
      setImported(await api.uploadRejects(file));
      await inbound.reload();
    });
  const trySample = (f: OutboundFile) =>
    action.run(async () => {
      const sample = await api.sampleReject(f.id);
      const file = new File([JSON.stringify(sample, null, 2)], `REJECT-${f.filename}`, { type: "application/json" });
      setImported(await api.uploadRejects(file));
      await inbound.reload();
    });

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Transmission</h1>
          <div className="muted small">
            Simulated DTCC/NSCC file exchange: files are written to a local folder and listed here; nothing is sent
          </div>
        </div>
        {operator && (
          <button className="btn btn-primary" disabled={action.busy} onClick={() => void run()} data-testid="run">
            Run transmission
          </button>
        )}
      </div>
      <ErrorBanner error={action.error} />
      {lastRun && (
        <div className="banner banner-info" data-testid="run-result">
          {lastRun}
        </div>
      )}
      <div className="grid-2">
        <Card title="Outbound application files" testId="outbound">
          <ErrorBanner error={outbound.error} />
          {!outbound.data?.length ? (
            <Empty>No files yet.</Empty>
          ) : (
            <table className="table compact">
              <thead>
                <tr>
                  <th>File</th>
                  <th>Cases</th>
                  <th>Created</th>
                  {operator && <th />}
                </tr>
              </thead>
              <tbody>
                {outbound.data.map((f) => (
                  <tr key={f.id} className={`clickable ${selected?.id === f.id ? "selected" : ""}`} onClick={() => void open(f)}>
                    <td className="mono small">{f.filename}</td>
                    <td>{f.record_count}</td>
                    <td className="small">{formatDate(f.created_at, true)}</td>
                    {operator && (
                      <td onClick={(e) => e.stopPropagation()}>
                        <button className="btn btn-small" disabled={action.busy} onClick={() => void trySample(f)}>
                          Simulate a reject
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
        <Card title={selected ? selected.filename : "File content"} testId="file-content">
          {selected ? (
            <>
              <div className="small muted">
                {selected.distributor_code} → {selected.carrier_code} · SHA-256 <span className="mono">{selected.sha256.slice(0, 16)}…</span>
                <div className="mono">{selected.path}</div>
              </div>
              <pre className="small" style={{ maxHeight: 360, overflow: "auto" }}>
                {selected.content}
              </pre>
            </>
          ) : (
            <Empty>Select a file to see what was written.</Empty>
          )}
        </Card>
      </div>
      {operator && (
        <Card title="Reject files from the carrier" testId="inbound">
          <div className="row gap wrap action-bar">
            <input
              type="file"
              aria-label="Reject file"
              accept="application/json,.json"
              disabled={action.busy}
              onChange={(e) => e.target.files?.[0] && void upload(e.target.files[0])}
            />
            <span className="small muted">
              Format <code>annx.dtcc_reject.v1</code>: carrier code and records with distributor code, confirmation number,
              reason code and reason. A rejected case stays Transmitted and is flagged (PD-07).
            </span>
          </div>
          {imported && <InboundResult file={imported} />}
          <h4>Imported files</h4>
          {!inbound.data?.length ? (
            <Empty>None yet.</Empty>
          ) : (
            <ul className="plain">
              {inbound.data.map((f) => (
                <li key={f.id} className="small">
                  <Badge tone={f.status === "processed" ? "success" : "danger"}>{f.status}</Badge>{" "}
                  <span className="mono">{f.filename}</span> · {f.matched} applied
                  {f.problems.length > 0 && <span className="warn-text"> · {f.problems.length} problem(s)</span>} ·{" "}
                  <span className="muted">{formatDate(f.created_at, true)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}
    </div>
  );
}

export function InboundResult({ file }: { file: InboundFile }) {
  return (
    <div className={`banner ${file.status === "processed" && !file.problems.length ? "banner-success" : "banner-warning"}`} data-testid="inbound-result">
      {file.filename}: {file.status}, {file.matched} reject(s) applied
      {file.problems.length > 0 && (
        <ul className="error-list">
          {file.problems.map((p, i) => (
            <li key={i}>
              {p.record !== null && <code>record {p.record + 1}</code>} {p.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
