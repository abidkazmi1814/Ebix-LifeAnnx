import { useState } from "react";
import { Card, Empty, ErrorBanner, useAction, useLoad } from "@lifeannx/components/ui";
import { useApi } from "../../auth";
import { ENVIRONMENTS, ProfileBadge } from "./common";

export function DistributorProfilesPanel() {
  const api = useApi();
  const [env, setEnv] = useState<string>("test");
  const list = useLoad(() => api.distributorProfiles(env || undefined), [api, env]);
  const action = useAction();

  const act = (fn: () => Promise<unknown>) =>
    action.run(async () => {
      await fn();
      await list.reload();
    });

  return (
    <Card
      title="Distributor profiles (selling agreements)"
      testId="distributor-profiles"
      actions={
        <select aria-label="Environment" value={env} onChange={(e) => setEnv(e.target.value)}>
          <option value="">All environments</option>
          {ENVIRONMENTS.map((e) => (
            <option key={e} value={e}>
              {e}
            </option>
          ))}
        </select>
      }
    >
      <p className="small muted">
        A product profile becomes active only while at least one linked distributor profile is active.
      </p>
      <ErrorBanner error={list.error ?? action.error} />
      {!list.data?.length ? (
        <Empty>No distributor profiles in this environment.</Empty>
      ) : (
        <table className="table compact">
          <thead>
            <tr>
              <th>Profile</th>
              <th>Distributor</th>
              <th>Env</th>
              <th>Products</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {list.data.map((d) => (
              <tr key={d.id}>
                <td>
                  <div className="mono strong">
                    {d.code} v{d.version}
                  </div>
                  <div className="small muted">{d.name}</div>
                </td>
                <td className="mono small">{d.distributor_partner_code}</td>
                <td className="small">{d.environment}</td>
                <td>{d.linked_products}</td>
                <td>
                  <ProfileBadge status={d.status} />
                </td>
                <td>
                  {d.status === "ready" && (
                    <button
                      className="btn btn-small btn-primary"
                      disabled={action.busy}
                      onClick={() => void act(() => api.activateDistributorProfile(d.id))}
                    >
                      Activate
                    </button>
                  )}
                  {d.status === "active" && (
                    <button
                      className="btn btn-small"
                      disabled={action.busy}
                      onClick={() => void act(() => api.deactivateDistributorProfile(d.id))}
                    >
                      Deactivate
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}
