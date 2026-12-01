# Fixed a bug in addAllAtIndex method. Closes #1433.

https://github.com/eclipse-collections/eclipse-collections/pull/1434

Compare 8a34cc65bd5449e4f45c9c39e75d7d92ec2717e6 with 88982ba82c3195039ace015ef8ba88ddc979cfe4. The JDK, ordered captured artifacts and freshly compiled public caller are prepared by verification/setups/assembly-eclipse-collections-1434/request.json.

- Intent. Every valid insertion reports its change and every invalid index is rejected. Domain `code >= 0 && code < 2865`.
- Control. The three companion indices preserve their expected exact receiver state. Domain `code >= 942 && code < 945`.
