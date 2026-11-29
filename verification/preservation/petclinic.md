## Preservation review

- Registered checks [2 blocked, 6 established, 1 refuted](#claim-a0b8f89cdbe505b57da05a3a).
- adapted: [3 established](#claim-31ed311007436de484f87401).
- old: [3 established](#claim-a0b8f89cdbe505b57da05a3a).
- oldBinaryNewRuntime: [2 blocked, 1 refuted](#claim-355d56dfb33dc9f4cb40c27a).
- Allowed differences none recorded explicitly.
- Established [old/startup](#claim-a0b8f89cdbe505b57da05a3a). GET /owners/new returns 200 with firstName and telephone fields.
- Refuted [oldBinaryNewRuntime/startup](#claim-355d56dfb33dc9f4cb40c27a).
- Framework declarations [51 preserved, 10 unresolved](#framework). Behavioral obligations [61 open](#framework).
- Public entries [4 of 17 in scope](#entries), [13 outside](#entries).
- Changed-method denominator **unavailable from this run**.
- [17 public entries](#entries) have open framework observations across [61 obligations](#framework).
- First missing observation [GET / result](#framework-13a68718865639142fc93378). a proof that both versions answer each request with the same value, under one environment model for both.
  A caller can observe this independently of startup. Start with one admitted request and compare this field on both deployments.

<a id="claims"></a>
### Claims and observations

<a id="claim-a0b8f89cdbe505b57da05a3a"></a>
**old/startup** · old · established

The observation is GET /owners/new returns 200 with firstName and telephone fields..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "39f0773e012679a586d675e6d13a86895fb6fa05699acd3813ac84eab6e50377"}.
The domain is {"acceptance": "GET /owners/new returns 200 with firstName and telephone fields.", "action": "Start the application and fetch the owner creation form.", "id": "startup"}. Recorded assumptions are null.

[Original evidence](<../change-verification/petclinic-cost.json>).

<a id="claim-eafb9f486a7882738338a996"></a>
**old/reject-owner** · old · established

The observation is The response redisplays the form with validation errors and does not create an owner with the submitted first name..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "7f00944302787c635ef5c727f4cb99b2223cb3a521ffc7a08d7482e403e527fa"}.
The domain is {"acceptance": "The response redisplays the form with validation errors and does not create an owner with the submitted first name.", "action": "Submit the owner form with an empty last name and a nonnumeric telephone.", "id": "reject-owner"}. Recorded assumptions are null.

[Original evidence](<../change-verification/petclinic-cost.json>).

<a id="claim-325889899e6cef51d6b532c7"></a>
**old/create-and-read-owner** · old · established

The observation is A redirect identifies the saved owner. Its detail page contains the supplied name and phone number. Searching the unique last name retrieves that owner..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "5b0ce2d31c31b24e1ea4ab711bfba4f3d980a52c60c029acc06be26178ca3d9f"}.
The domain is {"acceptance": "A redirect identifies the saved owner. Its detail page contains the supplied name and phone number. Searching the unique last name retrieves that owner.", "action": "Submit a valid owner, follow the new owner's detail link and search by last name.", "id": "create-and-read-owner"}. Recorded assumptions are null.

[Original evidence](<../change-verification/petclinic-cost.json>).

<a id="claim-355d56dfb33dc9f4cb40c27a"></a>
**oldBinaryNewRuntime/startup** · oldBinaryNewRuntime · refuted

The observation is GET /owners/new returns 200 with firstName and telephone fields..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "39f0773e012679a586d675e6d13a86895fb6fa05699acd3813ac84eab6e50377"}.
The domain is {"acceptance": "GET /owners/new returns 200 with firstName and telephone fields.", "action": "Start the application and fetch the owner creation form.", "id": "startup"}. Recorded assumptions are null.

[Original evidence](<../change-verification/petclinic-cost.json>).

<a id="claim-16d94422d4656bf75b7b40d1"></a>
**oldBinaryNewRuntime/reject-owner** · oldBinaryNewRuntime · blocked

The observation is The response redisplays the form with validation errors and does not create an owner with the submitted first name..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "7f00944302787c635ef5c727f4cb99b2223cb3a521ffc7a08d7482e403e527fa"}.
The domain is {"acceptance": "The response redisplays the form with validation errors and does not create an owner with the submitted first name.", "action": "Submit the owner form with an empty last name and a nonnumeric telephone.", "id": "reject-owner"}. Recorded assumptions are null.
First missing evidence: oldBinaryNewRuntime/startup.

[Original evidence](<../change-verification/petclinic-cost.json>).

<a id="claim-89c678f57b1e339b796e16d9"></a>
**oldBinaryNewRuntime/create-and-read-owner** · oldBinaryNewRuntime · blocked

The observation is A redirect identifies the saved owner. Its detail page contains the supplied name and phone number. Searching the unique last name retrieves that owner..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "5b0ce2d31c31b24e1ea4ab711bfba4f3d980a52c60c029acc06be26178ca3d9f"}.
The domain is {"acceptance": "A redirect identifies the saved owner. Its detail page contains the supplied name and phone number. Searching the unique last name retrieves that owner.", "action": "Submit a valid owner, follow the new owner's detail link and search by last name.", "id": "create-and-read-owner"}. Recorded assumptions are null.
First missing evidence: oldBinaryNewRuntime/startup.

[Original evidence](<../change-verification/petclinic-cost.json>).

<a id="claim-31ed311007436de484f87401"></a>
**adapted/startup** · adapted · established

The observation is GET /owners/new returns 200 with firstName and telephone fields..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "39f0773e012679a586d675e6d13a86895fb6fa05699acd3813ac84eab6e50377"}.
The domain is {"acceptance": "GET /owners/new returns 200 with firstName and telephone fields.", "action": "Start the application and fetch the owner creation form.", "id": "startup"}. Recorded assumptions are null.

[Original evidence](<../change-verification/petclinic-cost.json>).

<a id="claim-0d509c89e9d1f1fa780f5b66"></a>
**adapted/reject-owner** · adapted · established

The observation is The response redisplays the form with validation errors and does not create an owner with the submitted first name..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "7f00944302787c635ef5c727f4cb99b2223cb3a521ffc7a08d7482e403e527fa"}.
The domain is {"acceptance": "The response redisplays the form with validation errors and does not create an owner with the submitted first name.", "action": "Submit the owner form with an empty last name and a nonnumeric telephone.", "id": "reject-owner"}. Recorded assumptions are null.

[Original evidence](<../change-verification/petclinic-cost.json>).

<a id="claim-dfe4349fc74b843ff7d2d0b3"></a>
**adapted/create-and-read-owner** · adapted · established

The observation is A redirect identifies the saved owner. Its detail page contains the supplied name and phone number. Searching the unique last name retrieves that owner..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "5b0ce2d31c31b24e1ea4ab711bfba4f3d980a52c60c029acc06be26178ca3d9f"}.
The domain is {"acceptance": "A redirect identifies the saved owner. Its detail page contains the supplied name and phone number. Searching the unique last name retrieves that owner.", "action": "Submit a valid owner, follow the new owner's detail link and search by last name.", "id": "create-and-read-owner"}. Recorded assumptions are null.

[Original evidence](<../change-verification/petclinic-cost.json>).


<a id="entries"></a>
### Public entries

<a id="entry-f00d9b90eb37d44c239cbc42"></a>
- `GET /` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-285f8c4ba3d18fd3877fd554"></a>
- `GET /oups` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-303cbcd2d2c4e5616feeeeea"></a>
- `GET /owners` · in scope. in registered workflows.

<a id="entry-a2c0904486950f70d6469edc"></a>
- `GET /owners/find` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-4f18a5d7d4c3143a787d7ea0"></a>
- `GET /owners/new` · in scope. in registered workflows.

<a id="entry-9c663699f88cdfe95ba542c8"></a>
- `GET /owners/{ownerId}` · in scope. in registered workflows.

<a id="entry-933ec0db6c748766d3926576"></a>
- `GET /owners/{ownerId}/edit` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-8f3c91892dfc84d4330b7116"></a>
- `GET /owners/{ownerId}/pets/new` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-4af3e5701e49690f76faa505"></a>
- `GET /owners/{ownerId}/pets/{petId}/edit` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-3ac14b658738e55bca62ea9f"></a>
- `GET /owners/{ownerId}/pets/{petId}/visits/new` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-b4e7ec20745d531131229968"></a>
- `GET /vets` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-68218bccbe7ee4deef9fff0c"></a>
- `GET /vets.html` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-b4751f99499b238f2e249bea"></a>
- `POST /owners/new` · in scope. in registered workflows.

<a id="entry-b7a3cdd5874be48f1cb62c5e"></a>
- `POST /owners/{ownerId}/edit` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-a26c430b291707e57d74584f"></a>
- `POST /owners/{ownerId}/pets/new` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-1d10529d9d615234d25daf06"></a>
- `POST /owners/{ownerId}/pets/{petId}/edit` · outside scope. open: outside the frozen acceptance examples.

<a id="entry-da5642552d53269f51db2157"></a>
- `POST /owners/{ownerId}/pets/{petId}/visits/new` · outside scope. open: outside the frozen acceptance examples.


<a id="framework"></a>
### Framework obligations

<a id="framework-13a68718865639142fc93378"></a>
- `GET /` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-c09fbc08afeb9eddd15cf844"></a>
- `GET /` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-470e35ff7c2ccaa1bd45482d"></a>
- `GET /` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-e5baee6f4b0d9c2d72b97b16"></a>
- `GET /oups` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-822c0468ec75e52099d22545"></a>
- `GET /oups` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-6304b34ab2f920cb46de5876"></a>
- `GET /oups` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-9b0b3187fbddb588c0d4e226"></a>
- `GET /owners` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-49aeee8b64044c7b89ac5ec6"></a>
- `GET /owners` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-487a33e6aaed915150b7a443"></a>
- `GET /owners` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-a3610f525eea34914f2b1674"></a>
- `GET /owners` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-4739be6b35afb8c16351bafa"></a>
- `GET /owners/find` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-11198c1cec420ea8a18d3f73"></a>
- `GET /owners/find` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-8d05f96bd6288a39456981c6"></a>
- `GET /owners/find` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-ae8e0a48b1c959eb6cfea8dd"></a>
- `GET /owners/new` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-e4ca51c5add15198a21d1742"></a>
- `GET /owners/new` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-d06b97ef809f2716e91ca64a"></a>
- `GET /owners/new` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-c472dd5567c782ac967e9284"></a>
- `GET /owners/{ownerId}` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-2799077464d722d2cca8bfdb"></a>
- `GET /owners/{ownerId}` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-248e6e0c8216afcd12925540"></a>
- `GET /owners/{ownerId}` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-10ab07a6070cbddd7b595c23"></a>
- `GET /owners/{ownerId}/edit` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-67fc466823b38911a23ffed0"></a>
- `GET /owners/{ownerId}/edit` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-f2119bb99e20be1521bf514d"></a>
- `GET /owners/{ownerId}/edit` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-85d3acd68c0053478ffe5426"></a>
- `GET /owners/{ownerId}/edit` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-45ecb5e8edc2967765987a31"></a>
- `GET /owners/{ownerId}/pets/new` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-870c6f9c57aa513c2811bf9d"></a>
- `GET /owners/{ownerId}/pets/new` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-7df3696be31e2b77f7de1fb4"></a>
- `GET /owners/{ownerId}/pets/new` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-0411b557d8131047f2f5b63a"></a>
- `GET /owners/{ownerId}/pets/new` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-c825f3d5df05c6c62933bc0c"></a>
- `GET /owners/{ownerId}/pets/{petId}/edit` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-ec807ec31e89ab694b4e8725"></a>
- `GET /owners/{ownerId}/pets/{petId}/edit` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-c93b62c68d5aa39d1daf97af"></a>
- `GET /owners/{ownerId}/pets/{petId}/edit` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-615d2381ed5fafe9216ff457"></a>
- `GET /owners/{ownerId}/pets/{petId}/edit` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-61601f8eb5b5ff4d5ba3778d"></a>
- `GET /owners/{ownerId}/pets/{petId}/visits/new` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-78fd786a012802c9d41e7861"></a>
- `GET /owners/{ownerId}/pets/{petId}/visits/new` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-b0dc45834693181de68b818e"></a>
- `GET /owners/{ownerId}/pets/{petId}/visits/new` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-e475f34768ff8ee32885f505"></a>
- `GET /vets` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-e64aa7efe204da966ab0b869"></a>
- `GET /vets` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-733ef4237954edb86db37a4e"></a>
- `GET /vets` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-dbb3e7da520a516158d0480a"></a>
- `GET /vets.html` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-4b9ea76011e99f259c061e5a"></a>
- `GET /vets.html` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-4b613411580ffd6128e77a82"></a>
- `GET /vets.html` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-873a11d9a8516d0e1061bbfc"></a>
- `GET /vets.html` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-624685c2126b8f9b7e33bdb8"></a>
- `POST /owners/new` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-f7e0c9db08e1e8a2a2b090b6"></a>
- `POST /owners/new` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-2b1b7627e473b58b43e6045b"></a>
- `POST /owners/new` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-53782be429c12b00c6d1f9d7"></a>
- `POST /owners/new` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-555e85b8714ac35e2799ef7c"></a>
- `POST /owners/{ownerId}/edit` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-afe0e139483786d8caf70114"></a>
- `POST /owners/{ownerId}/edit` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-9574153d41bd9f0115541bf6"></a>
- `POST /owners/{ownerId}/edit` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-300b8c47e461859cee239621"></a>
- `POST /owners/{ownerId}/edit` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-6e097b3eab7104b2560b683c"></a>
- `POST /owners/{ownerId}/pets/new` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-667e74a55dc0520b6153a5b2"></a>
- `POST /owners/{ownerId}/pets/new` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-500db36095445346252ff327"></a>
- `POST /owners/{ownerId}/pets/new` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-05088749a1633632c5818698"></a>
- `POST /owners/{ownerId}/pets/new` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-637f627bd11265ca27f6540e"></a>
- `POST /owners/{ownerId}/pets/{petId}/edit` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-589c17afcc079e0450be3cbf"></a>
- `POST /owners/{ownerId}/pets/{petId}/edit` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-d4bf1ff21081da00fd969678"></a>
- `POST /owners/{ownerId}/pets/{petId}/edit` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-94bab8bc90b89994b0406263"></a>
- `POST /owners/{ownerId}/pets/{petId}/edit` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.

<a id="framework-ce9568ad2db2f29738900505"></a>
- `POST /owners/{ownerId}/pets/{petId}/visits/new` · result. Declaration preserved. Behavior open. a proof that both versions answer each request with the same value, under one environment model for both.

<a id="framework-18f73ce18d6cd3879456b121"></a>
- `POST /owners/{ownerId}/pets/{petId}/visits/new` · exception. Declaration preserved. Behavior open. a proof that for each request both versions return normally or both throw, and throw the same category.

<a id="framework-f1fea736ce6e7758dc84adee"></a>
- `POST /owners/{ownerId}/pets/{petId}/visits/new` · status. Declaration preserved. Behavior open. a proof that both versions take the same outcome for each request, so that they answer with the same status.

<a id="framework-72addae1107a78d9d5e6ab91"></a>
- `POST /owners/{ownerId}/pets/{petId}/visits/new` · unresolved. Declaration unresolved. Behavior open. a model of what the analysis can't see: until then no obligation of this entry point is discharged without the assumption that it doesn't matter.


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates


### Inventory limits

- the saved record lacks the full ordered deployment identities
