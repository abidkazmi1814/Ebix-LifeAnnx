import { useState } from "react";
import { Card, Empty, ErrorBanner, formatDate, useAction, useLoad } from "@lifeannx/components/ui";
import type { ProfileMessageDetail } from "../../api/types";
import { useApi } from "../../auth";
import { ErrorList, ProfileBadge, StatusHistory } from "./common";

export function MessagesPanel() {
  const api = useApi();
  const list = useLoad(() => api.profileMessages(), [api]);
  const [selected, setSelected] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const action = useAction();

  const upload = () =>
    action.run(async () => {
      if (!file) return;
      const msg = await api.uploadProfileMessage(file);
      setFile(null);
      setInputKey((k) => k + 1);
      setSelected(msg.id);
      await list.reload();
    });

  return (
    <div className="grid-2">
      <div className="stack">
        <Card title="Upload a profile message" testId="upload-card">
          <p className="small muted">
            Synthetic JSON stand-in for the ACORD profile message (file specification still to be confirmed). Samples:{" "}
            <code>backend/annx/samples/</code>. Messages are loaded into the test environment.
          </p>
          <div className="row gap wrap">
            <input
              key={inputKey}
              type="file"
              accept=".json,application/json"
              aria-label="Profile message file"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
            <button className="btn btn-primary" disabled={!file || action.busy} onClick={() => void upload()}>
              {action.busy ? "Processing…" : "Upload"}
            </button>
          </div>
          <ErrorBanner error={action.error} />
        </Card>
        <Card title="Profile messages">
          <ErrorBanner error={list.error} />
          {!list.data?.length ? (
            <Empty>No messages yet.</Empty>
          ) : (
            <table className="table compact" data-testid="messages-table">
              <thead>
                <tr>
                  <th>File</th>
                  <th>Uploaded</th>
                  <th>Profiles</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {list.data.map((m) => (
                  <tr
                    key={m.id}
                    className={`clickable ${selected === m.id ? "selected" : ""}`}
                    onClick={() => setSelected(m.id)}
                  >
                    <td className="small">{m.filename}</td>
                    <td className="small">{formatDate(m.created_at, true)}</td>
                    <td className="small">
                      {m.status === "accepted" ? `${m.summary.valid} valid · ${m.summary.invalid} invalid` : "—"}
                    </td>
                    <td>
                      <ProfileBadge status={m.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>
      {selected ? (
        <MessageDetail key={selected} id={selected} />
      ) : (
        <Card title="Message details">
          <Empty>Upload or select a message.</Empty>
        </Card>
      )}
    </div>
  );
}

function MessageDetail({ id }: { id: string }) {
  const api = useApi();
  const detail = useLoad(() => api.profileMessage(id), [api, id]);
  if (!detail.data) return <Card title="Message details">{detail.error ? <ErrorBanner error={detail.error} /> : "Loading…"}</Card>;
  return <MessageResult message={detail.data} />;
}

/** US-11: message status sequence, then every profile with Valid/Invalid, its error count and errors. */
export function MessageResult({ message: m }: { message: ProfileMessageDetail }) {
  const profiles = [
    ...m.distributor_profiles.map((d) => ({
      id: d.id,
      kind: "Distributor profile",
      label: `${d.code} v${d.version}`,
      status: d.status,
      errors: d.validation_errors,
    })),
    ...m.product_profiles.map((p) => ({
      id: p.id,
      kind: "Product profile",
      label: `${p.carrier_product_code} v${p.version}`,
      status: p.status,
      errors: p.validation_errors,
    })),
  ];
  return (
    <Card title={m.filename} testId="message-result">
      <div className="status-chain" data-testid="message-chain">
        {m.history.map((h, i) => (
          <span key={i}>
            {i > 0 && <span className="muted"> → </span>}
            <ProfileBadge status={h.to_status} />
          </span>
        ))}
      </div>
      <ErrorList errors={m.errors} />
      {profiles.length > 0 && (
        <ul className="plain profile-results">
          {profiles.map((p) => (
            <li key={p.id} data-testid="profile-result">
              <div className="row between wrap">
                <span>
                  <span className="small muted">{p.kind}</span> <span className="mono strong">{p.label}</span>
                </span>
                <span>
                  {p.status === "invalid" ? (
                    <span className="badge badge-danger">
                      invalid · {p.errors.length} error{p.errors.length === 1 ? "" : "s"}
                    </span>
                  ) : (
                    <span className="badge badge-success">valid</span>
                  )}{" "}
                  <ProfileBadge status={p.status} />
                </span>
              </div>
              <ErrorList errors={p.errors} />
            </li>
          ))}
        </ul>
      )}
      <h4>Status history</h4>
      <StatusHistory history={m.history} />
      <p className="small muted mono">sha256 {m.sha256.slice(0, 16)}…</p>
    </Card>
  );
}
