## Preservation review

- Registered checks [1 established](#claim-43d4cb47f84fc11ec61b37cc).
- Additional checks [1 refuted](#claim-f3da9d4c7da2c40e56aaa99b).
- Control checks [3 established, 1 refuted](#claim-d5a4853ddbefd6704c0fb9fe).
- old provider first control [request](#claim-9fb3aa4cb7b818ac9bed9f5c) refuted on 2 inputs.
- new provider first control [request](#claim-455750904c6d1682265de9a8) established on 2 inputs.
- Allowed differences none recorded explicitly.
- Established [response](#claim-43d4cb47f84fc11ec61b37cc). The original Wire response converter decodes the developer fixture and returns the phone-number field.
- Refuted [request](#claim-f3da9d4c7da2c40e56aaa99b). Input ["(519) 867-5309"] gave {"return": "Cg4oNTE5KSA4NjctNTMwOQ=="} on the parent and {"throws": "java.lang.NoSuchMethodError"} on the landing runtime.
- Public entries [2 of 5 in scope](#entries), [3 outside](#entries).
- Changed-method denominator **unavailable from this run**.
- First missing public check [retrofit2.converter.wire.WireConverterFactory#create()Lretrofit2/converter/wire/WireConverterFactory;](#entry-feff79f88afec8e87686afbe). receiver, domain and intended observation have not been supplied.

<a id="claims"></a>
### Claims and observations

<a id="claim-43d4cb47f84fc11ec61b37cc"></a>
**response** · cold · established

The observation is The original Wire response converter decodes the developer fixture and returns the phone-number field..
The recorded intent is null, supplied by {"kind": "selected claim", "record": "76ce35943d4a8b5b5b06b1628c6998c616db032781b19a413f5fe77f12b9c95b"}.
The domain is [{"args": ["Cg4oNTE5KSA4NjctNTMwOQ=="], "expected": {"return": "(519) 867-5309"}}, {"args": ["CgMxMjM="], "expected": {"return": "123"}}]. Recorded assumptions are ["The factory and generated Phone are constructed afresh. The converter observes only its supplied value and pinned classpath. No external service, clock, entropy or concurrent application mutation contributes to the observed bytes or exception."].

[Original evidence](<../change-verification/wire/response.json>).

<a id="claim-f3da9d4c7da2c40e56aaa99b"></a>
**request** · cold · refuted

The observation is Serialize a real Phone through the other half of the registered request/response test and read the outbound protobuf bytes..
The recorded intent is null, supplied by {"kind": "inferred default", "record": "cc18fd519e7ce92b7ef2aaa444e28ea23153d38692026ada194f8828dd5cafcb"}.
The domain is [{"args": ["(519) 867-5309"], "expected": {"return": "Cg4oNTE5KSA4NjctNTMwOQ=="}}, {"args": ["123"], "expected": {"return": "CgMxMjM="}}]. Recorded assumptions are ["The factory and generated Phone are constructed afresh. The converter observes only its supplied value and pinned classpath. No external service, clock, entropy or concurrent application mutation contributes to the observed bytes or exception."].
Witness: {"arguments": ["(519) 867-5309"], "expected": {"return": "Cg4oNTE5KSA4NjctNTMwOQ=="}, "id": "9735d902e66213b8a87f469258b92190c1ab83f12f78e967c0aa05d662cfe097", "input": 0, "new": {"throws": "java.lang.NoSuchMethodError"}, "old": {"return": "Cg4oNTE5KSA4NjctNTMwOQ=="}, "status": "refuted"}.

[Original evidence](<../change-verification/wire/request.json>).

<a id="claim-d5a4853ddbefd6704c0fb9fe"></a>
**response** · old provider first · established

The observation is null.
The recorded intent is null, supplied by {"kind": "control", "record": "76ce35943d4a8b5b5b06b1628c6998c616db032781b19a413f5fe77f12b9c95b"}.
The domain is null. Recorded assumptions are ["The factory and generated Phone are constructed afresh. The converter observes only its supplied value and pinned classpath. No external service, clock, entropy or concurrent application mutation contributes to the observed bytes or exception."].

<a id="claim-9fb3aa4cb7b818ac9bed9f5c"></a>
**request** · old provider first · refuted

The observation is null.
The recorded intent is null, supplied by {"kind": "control", "record": "cc18fd519e7ce92b7ef2aaa444e28ea23153d38692026ada194f8828dd5cafcb"}.
The domain is null. Recorded assumptions are ["The factory and generated Phone are constructed afresh. The converter observes only its supplied value and pinned classpath. No external service, clock, entropy or concurrent application mutation contributes to the observed bytes or exception."].
Witness: {"arguments": ["(519) 867-5309"], "expected": {"return": "Cg4oNTE5KSA4NjctNTMwOQ=="}, "id": "1253e838e3949dd37efe0b52dba249d21ed011761b90a9368fec65ff2078dec9", "input": 0, "new": {"throws": "java.lang.NoSuchMethodError"}, "old": {"return": "Cg4oNTE5KSA4NjctNTMwOQ=="}, "status": "refuted"}.

<a id="claim-45dc95b4476aa5632021180e"></a>
**response** · new provider first · established

The observation is null.
The recorded intent is null, supplied by {"kind": "control", "record": "76ce35943d4a8b5b5b06b1628c6998c616db032781b19a413f5fe77f12b9c95b"}.
The domain is null. Recorded assumptions are ["The factory and generated Phone are constructed afresh. The converter observes only its supplied value and pinned classpath. No external service, clock, entropy or concurrent application mutation contributes to the observed bytes or exception."].

<a id="claim-455750904c6d1682265de9a8"></a>
**request** · new provider first · established

The observation is null.
The recorded intent is null, supplied by {"kind": "control", "record": "cc18fd519e7ce92b7ef2aaa444e28ea23153d38692026ada194f8828dd5cafcb"}.
The domain is null. Recorded assumptions are ["The factory and generated Phone are constructed afresh. The converter observes only its supplied value and pinned classpath. No external service, clock, entropy or concurrent application mutation contributes to the observed bytes or exception."].


<a id="entries"></a>
### Public entries

<a id="entry-feff79f88afec8e87686afbe"></a>
- `retrofit2.converter.wire.WireConverterFactory#create()Lretrofit2/converter/wire/WireConverterFactory;` · outside scope. receiver, domain and intended observation have not been supplied.

<a id="entry-98f67e7c1c04104d5cc2c309"></a>
- `retrofit2.converter.wire.WireConverterFactory#requestBodyConverter(Ljava/lang/reflect/Type;[Ljava/lang/annotation/Annotation;[Ljava/lang/annotation/Annotation;Lretrofit2/Retrofit;)Lretrofit2/Converter;` · outside scope. receiver, domain and intended observation have not been supplied.

<a id="entry-cf448f36b8487d70d3749d2b"></a>
- `retrofit2.converter.wire.WireConverterFactory#responseBodyConverter(Ljava/lang/reflect/Type;[Ljava/lang/annotation/Annotation;Lretrofit2/Retrofit;)Lretrofit2/Converter;` · outside scope. receiver, domain and intended observation have not been supplied.

<a id="entry-0e0299fac3f5770a23414ae5"></a>
- `retrofit2.converter.wire.WireRequestBodyConverter#convert(Lcom/squareup/wire/Message;)Lokhttp3/RequestBody;` · in scope. finite caller observation supplied.

<a id="entry-fae6a34a24d9473a8c3cba0d"></a>
- `retrofit2.converter.wire.WireResponseBodyConverter#convert(Lokhttp3/ResponseBody;)Lcom/squareup/wire/Message;` · in scope. finite caller observation supplied.


<a id="framework"></a>
### Framework obligations


<a id="bytecode"></a>
### Changed bytecode


<a id="candidates"></a>
### Additional candidates

