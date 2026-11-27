/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Input } from "@makeplane/propel/components/input";
import { Select, SelectContent, SelectItem, SelectList, SelectTrigger } from "@makeplane/propel/components/select";
import { setToast } from "@plane/blocks/toast";
import { InstanceService } from "@plane/services";
import type { TInstanceServiceTokenAccess, TInstanceServiceTokenCreated } from "@plane/types";
// hooks
import { useWorkspace } from "@/hooks/store";

type Props = {
  isOpen: boolean;
  handleClose: () => void;
  onCreated: (token: TInstanceServiceTokenCreated) => Promise<void>;
};

type TApiError = { error?: string };

const instanceService = new InstanceService();

const ACCESS_ITEMS: Record<TInstanceServiceTokenAccess, string> = {
  read: "Read only (Copilot connector)",
  act_as: "Acts for the person (MCP)",
};

const ACCESS_HELP: Record<TInstanceServiceTokenAccess, string> = {
  read: "The bot joins every project of the workspace, including projects created later. It can read all work items, states, comments and members, but cannot change anything. It does not appear in member lists or pickers and cannot sign in.",
  act_as:
    "Every request names a person (X-Plane-Act-As header) and runs as that person, so changes appear in Plane as made by them. The person sees and changes only the work items assigned to them (the project lead: also the unassigned ones): state, priority, description, dates and comments. Only the project lead can also rename them, change who they are assigned to, create and delete work items. Works only in this workspace. Give it only to a server that checks who the person is (MCP with Microsoft Entra sign-in).",
};

/** Today in the browser's time zone, as the `min` of a date field: a token cannot expire in the past. */
const today = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};

export const CreateBotTokenModal = observer(function CreateBotTokenModal(props: Props) {
  const { isOpen, handleClose, onCreated } = props;
  // store
  const { workspaceIds, getWorkspaceById } = useWorkspace();
  // states
  const [workspaceId, setWorkspaceId] = useState("");
  const [access, setAccess] = useState<TInstanceServiceTokenAccess>("read");
  const [label, setLabel] = useState("");
  const [description, setDescription] = useState("");
  const [expiresOn, setExpiresOn] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  const workspaceItems: Record<string, string> = {};
  for (const id of workspaceIds) {
    const workspace = getWorkspaceById(id);
    if (workspace) workspaceItems[id] = `${workspace.name} (${workspace.slug})`;
  }
  const canSave = Boolean(workspaceId) && label.trim().length > 0 && !isSaving;

  const reset = () => {
    setWorkspaceId("");
    setAccess("read");
    setLabel("");
    setDescription("");
    setExpiresOn("");
  };

  const close = () => {
    reset();
    handleClose();
  };

  const handleSave = async () => {
    setIsSaving(true);
    try {
      const created = await instanceService.createServiceToken({
        workspace: workspaceId,
        access,
        label: label.trim(),
        description: description.trim(),
        expired_at: expiresOn || null,
      });
      reset();
      await onCreated(created);
    } catch (error) {
      setToast({
        type: "error",
        title: "Could not create the token",
        message: (error as TApiError)?.error ?? "Something went wrong.",
      });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!open) close();
      }}
    >
      <DialogContent size="sm">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>Create bot token</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-4">
              <div className="flex flex-col gap-1.5 text-body-sm-medium text-primary">
                <span>Workspace</span>
                <Select
                  items={workspaceItems}
                  value={workspaceId}
                  onValueChange={(selected) => setWorkspaceId(String(selected ?? ""))}
                >
                  <SelectTrigger size="lg" placeholder="Select a workspace" />
                  <SelectContent>
                    <SelectList>
                      {Object.entries(workspaceItems).map(([value, itemLabel]) => (
                        <SelectItem key={value} value={value} label={itemLabel} size="lg" />
                      ))}
                    </SelectList>
                  </SelectContent>
                </Select>
              </div>
              <div className="flex flex-col gap-1.5 text-body-sm-medium text-primary">
                <span>Access</span>
                <Select
                  items={ACCESS_ITEMS}
                  value={access}
                  onValueChange={(selected) => setAccess(selected === "act_as" ? "act_as" : "read")}
                >
                  <SelectTrigger size="lg" placeholder="Select access" />
                  <SelectContent>
                    <SelectList>
                      {Object.entries(ACCESS_ITEMS).map(([value, itemLabel]) => (
                        <SelectItem key={value} value={value} label={itemLabel} size="lg" />
                      ))}
                    </SelectList>
                  </SelectContent>
                </Select>
              </div>
              <div className="flex flex-col gap-1.5 text-body-sm-medium text-primary">
                <label htmlFor="bot-token-label">Name</label>
                <Input
                  id="bot-token-label"
                  size="lg"
                  maxLength={255}
                  placeholder={access === "act_as" ? "MCP server" : "Microsoft 365 Copilot connector"}
                  value={label}
                  onChange={(event) => setLabel(event.target.value)}
                />
              </div>
              <div className="flex flex-col gap-1.5 text-body-sm-medium text-primary">
                <label htmlFor="bot-token-description">What it is for (optional)</label>
                <Input
                  id="bot-token-description"
                  size="lg"
                  placeholder={
                    access === "act_as" ? "Copilot changes work items for the signed-in person" : "Graph connector sync"
                  }
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                />
              </div>
              <div className="flex flex-col gap-1.5 text-body-sm-medium text-primary">
                <label htmlFor="bot-token-expiry">Expires on (optional)</label>
                <Input
                  id="bot-token-expiry"
                  type="date"
                  size="lg"
                  min={today()}
                  value={expiresOn}
                  onChange={(event) => setExpiresOn(event.target.value)}
                />
                <span className="text-body-xs-regular text-secondary">
                  The token works through the whole of that day. Leave empty for a token that does not expire.
                </span>
              </div>
              <p className="rounded-md bg-layer-1 p-3 text-body-xs-regular text-secondary">{ACCESS_HELP[access]}</p>
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" onClick={close} label="Cancel" />
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            loading={isSaving}
            disabled={!canSave}
            onClick={() => {
              void handleSave();
            }}
            label={isSaving ? "Creating" : "Create token"}
          />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
});
