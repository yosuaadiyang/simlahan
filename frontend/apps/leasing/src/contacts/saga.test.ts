import { describe, expect, it } from "vitest";
import { call, put } from "redux-saga/effects";
import { SubmissionError } from "redux-form";
import { fetchSingleContactSaga } from "./saga";
import { notFound, receiveSingleContact } from "./actions";
import { fetchSingleContact } from "./requests";
import { receiveError } from "@/api/slice";

const run = (statusCode: number, bodyAsJson: Record<string, any>) => {
  const saga = fetchSingleContactSaga({ payload: 5, type: "any" } as any);
  expect(saga.next().value).toEqual(call(fetchSingleContact, 5));
  const effects: any[] = [];
  let step = saga.next({ response: { status: statusCode }, bodyAsJson });
  while (!step.done) {
    effects.push(step.value);
    step = saga.next();
  }
  return effects;
};

describe("fetchSingleContactSaga", () => {
  it("stores the contact on success", () => {
    expect(run(200, { id: 5 })).toEqual([put(receiveSingleContact({ id: 5 }))]);
  });

  it("stops loading and shows the message when the contact is missing", () => {
    const body = { detail: "Data tidak ditemukan atau sudah dihapus." };
    expect(run(404, body)).toEqual([
      put(notFound()),
      put(receiveError(new SubmissionError({ ...body }))),
    ]);
  });

  it.each([401, 403])("stops loading on %i", (statusCode) => {
    expect(run(statusCode, {})).toEqual([put(notFound())]);
  });
});
