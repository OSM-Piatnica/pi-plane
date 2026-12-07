/**
 * Copyright (c) 2026-present Okręgowa Spółdzielnia Mleczarska w Piątnicy
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { action, makeObservable, observable, runInAction } from "mobx";
import type { TDocumentAnnotation, TDocumentAnnotationCreate, TDocumentVersionRef } from "@plane/types";
import { versionKey } from "@/components/document-annotations/helpers";
import { DocumentAnnotationService } from "@/services/document/document-annotation.service";

export interface IDocumentAnnotationStore {
  /** Remarks and replies by document version (`documentId:number`); undefined until fetched. */
  annotationsByVersion: Record<string, TDocumentAnnotation[] | undefined>;
  getAnnotations: (version: Pick<TDocumentVersionRef, "documentId" | "number">) => TDocumentAnnotation[] | undefined;
  fetchAnnotations: (version: TDocumentVersionRef) => Promise<TDocumentAnnotation[]>;
  addAnnotation: (version: TDocumentVersionRef, data: TDocumentAnnotationCreate) => Promise<TDocumentAnnotation>;
  reply: (version: TDocumentVersionRef, parentId: string, body: string) => Promise<TDocumentAnnotation>;
  editAnnotation: (version: TDocumentVersionRef, annotationId: string, body: string) => Promise<TDocumentAnnotation>;
  setResolved: (version: TDocumentVersionRef, annotationId: string, resolved: boolean) => Promise<TDocumentAnnotation>;
  removeAnnotation: (version: TDocumentVersionRef, annotationId: string) => Promise<void>;
}

/** Remarks on document versions (C3, docs/annotations.md). The server is the source of truth; lists are replaced. */
export class DocumentAnnotationStore implements IDocumentAnnotationStore {
  annotationsByVersion: Record<string, TDocumentAnnotation[] | undefined> = {};

  service = new DocumentAnnotationService();

  constructor() {
    makeObservable(this, {
      annotationsByVersion: observable,
      fetchAnnotations: action,
      addAnnotation: action,
      reply: action,
      editAnnotation: action,
      setResolved: action,
      removeAnnotation: action,
    });
  }

  getAnnotations = (version: Pick<TDocumentVersionRef, "documentId" | "number">) =>
    this.annotationsByVersion[versionKey(version)];

  private replace(version: TDocumentVersionRef, update: (list: TDocumentAnnotation[]) => TDocumentAnnotation[]) {
    const key = versionKey(version);
    this.annotationsByVersion[key] = update(this.annotationsByVersion[key] ?? []);
  }

  private upsert(version: TDocumentVersionRef, annotation: TDocumentAnnotation) {
    this.replace(version, (list) =>
      list.some((item) => item.id === annotation.id)
        ? list.map((item) => (item.id === annotation.id ? annotation : item))
        : [...list, annotation]
    );
  }

  fetchAnnotations = async (version: TDocumentVersionRef) => {
    const annotations = await this.service.list(version);
    runInAction(() => {
      this.annotationsByVersion[versionKey(version)] = annotations;
    });
    return annotations;
  };

  addAnnotation = async (version: TDocumentVersionRef, data: TDocumentAnnotationCreate) => {
    const annotation = await this.service.create(version, data);
    runInAction(() => this.upsert(version, annotation));
    return annotation;
  };

  reply = async (version: TDocumentVersionRef, parentId: string, body: string) => {
    const annotation = await this.service.create(version, { parent: parentId, body });
    runInAction(() => this.upsert(version, annotation));
    return annotation;
  };

  editAnnotation = async (version: TDocumentVersionRef, annotationId: string, body: string) => {
    const annotation = await this.service.edit(version, annotationId, body);
    runInAction(() => this.upsert(version, annotation));
    return annotation;
  };

  setResolved = async (version: TDocumentVersionRef, annotationId: string, resolved: boolean) => {
    const annotation = await this.service.setResolved(version, annotationId, resolved);
    runInAction(() => this.upsert(version, annotation));
    return annotation;
  };

  removeAnnotation = async (version: TDocumentVersionRef, annotationId: string) => {
    await this.service.remove(version, annotationId);
    runInAction(() =>
      this.replace(version, (list) => list.filter((item) => item.id !== annotationId && item.parent !== annotationId))
    );
  };
}
