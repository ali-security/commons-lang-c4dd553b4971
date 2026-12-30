#!/usr/bin/env python3
# Licensed to the Apache Software Foundation (ASF) under one or more
# contributor license agreements.  See the NOTICE file distributed with
# this work for additional information regarding copyright ownership.
# The ASF licenses this file to You under the Apache License, Version 2.0
# (the "License"); you may not use this file except in compliance with
# the License.  You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Print a compact surefire result summary: every skipped test with its reason, then totals."""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

REPORTS = sys.argv[1] if len(sys.argv) > 1 else "target/surefire-reports"
TEST_SRC = "src/test/java"


def source_reason(classname, method):
    """Return the @Disabled/assume line and any JIRA @see of the test source, as the skip reason."""
    path = os.path.join(TEST_SRC, *classname.split(".")) + ".java"
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    notes = []
    for i, line in enumerate(lines):
        if re.search(r"\b(void|public)\s+" + re.escape(method) + r"\s*\(", line):
            for j in range(max(0, i - 4), i):
                if "@Disabled" in lines[j]:
                    notes.append("upstream %s at %s:%d" % (lines[j].strip(), path, j + 1))
            body = "".join(lines[i:i + 15])
            m = re.search(r"assume\w*\([^;]*\);", body)
            if m:
                notes.append("assumption `%s`" % m.group(0))
            break
    see = [l.strip(" *\n") for l in lines if "@see" in l and "issues.apache.org" in l]
    if see:
        notes.append("class doc: " + re.sub(r"<[^>]+>", "", see[0]))
    return "; ".join(notes)


total = failures = errors = skipped = 0
skips = []
for report in sorted(glob.glob(os.path.join(REPORTS, "TEST-*.xml"))):
    root = ET.parse(report).getroot()
    total += int(root.get("tests", 0))
    failures += int(root.get("failures", 0))
    errors += int(root.get("errors", 0))
    skipped += int(root.get("skipped", 0))
    for case in root.iter("testcase"):
        node = case.find("skipped")
        if node is not None:
            cls, name = case.get("classname", ""), case.get("name", "")
            method = name.split("(")[0]
            msg = (node.get("message") or node.text or "").strip()
            skips.append((cls, name, msg, source_reason(cls, method)))

print("=" * 72)
print("SUREFIRE SUMMARY (%s)" % REPORTS)
for cls, name, msg, reason in skips:
    print("SKIPPED %s#%s -- reason: %s%s" % (cls, name, msg or "(no message)", " [" + reason + "]" if reason else ""))
passed = total - failures - errors - skipped
print("TOTAL tests run=%d, passed=%d, failures=%d, errors=%d, skipped=%d" % (total, passed, failures, errors, skipped))
print("=" * 72)
if total == 0:
    sys.exit("no surefire reports found")
