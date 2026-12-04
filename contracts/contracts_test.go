package contracts_test
import (lnjbytes "bytes"; lnjb64 "encoding/base64"; lnjjson "encoding/json"; lnjnet "net"; lnjhttp "net/http"; lnjos "os"; lnjstrconv "strconv"; lnjstrings "strings"; lnjsync "sync"; lnjtime "time")  // Lineaje guardrail helper — stdlib only, no go get needed

import (
	"encoding/json"
	"strings"
	"testing"

	"github.com/The-Vibe-Company/quivr/contracts"
	"github.com/santhosh-tekuri/jsonschema/v6"
	"gopkg.in/yaml.v3"
)

// TestHTTPContractAliasesSharedManifestSchemas fails when openapi.yaml
// redefines a shape owned by the shared Manifest schema instead of aliasing it.
func TestHTTPContractAliasesSharedManifestSchemas(t *testing.T) {
	var doc struct {
		Components struct {
			Schemas map[string]map[string]any `yaml:"schemas"`
		} `yaml:"components"`
	}
	if err := yaml.Unmarshal(contracts.OpenAPI(), &doc); err != nil {
		t.Fatal(err)
	}
	shared := sharedDefs(t)
	if len(shared) == 0 {
		t.Fatal("shared Manifest schema declares no $defs")
	}
	for name := range shared {
		got, ok := doc.Components.Schemas[name]
		if !ok {
			t.Errorf("openapi.yaml lacks component %s aliasing the shared schema", name)
			continue
		}
		want := contracts.SharedManifestRef + "#/$defs/" + name
		if len(got) != 1 || got["$ref"] != want {
			t.Errorf("openapi.yaml component %s = %v; want only $ref %s (edit contracts/shared/v0/manifest.schema.json instead)", name, got, want)
		}
	}
}

// TestPluginSchemasDoNotRedefineSharedShapes fails when a Plugin Protocol schema
// declares its own copy of a shared shape.
func TestPluginSchemasDoNotRedefineSharedShapes(t *testing.T) {
	shared := sharedDefs(t)
	schemas := contracts.PluginSchemas()
	if len(schemas) == 0 {
		t.Fatal("no Plugin Protocol schemas embedded")
	}
	for file, raw := range schemas {
		var doc struct {
			Defs map[string]any `json:"$defs"`
		}
		if err := json.Unmarshal(raw, &doc); err != nil {
			t.Fatalf("%s: %v", file, err)
		}
		for name := range doc.Defs {
			if _, owned := shared[name]; owned {
				t.Errorf("%s redefines shared shape %s; reference the shared schema instead", file, name)
			}
		}
	}
}

// TestCompilerResolvesSharedReferences proves both contracts compile against the
// one shared Manifest source.
func TestCompilerResolvesSharedReferences(t *testing.T) {
	compiler, err := contracts.NewCompiler()
	if err != nil {
		t.Fatal(err)
	}
	ingest, err := compiler.Compile(contracts.HTTPSchema("IngestCommand"))
	if err != nil {
		t.Fatal(err)
	}
	command := `{"idempotency_key":"k","source":{"corpus_id":"c","namespace":"n","record_key":"r"},
	  "content":{"kind":"manifest","parts":[{"key":"a","role":"body","content":{"kind":"text","text":"x"}}]}}`
	if err := ingest.Validate(decode(t, command)); err != nil {
		t.Fatalf("valid manifest command rejected: %v", err)
	}
	if err := ingest.Validate(decode(t, strings.Replace(command, `"role":"body",`, ``, 1))); err == nil {
		t.Fatal("Part without role accepted through the shared schema")
	}
	for file := range contracts.PluginSchemas() {
		if _, err := compiler.Compile(contracts.PluginSchema(file)); err != nil {
			t.Errorf("%s: %v", file, err)
		}
	}
}

// TestCommonMetadataSchema keeps the reserved source metadata contract
// executable at its owner boundary. The inputs use literal wire keys so a
// renamed Go field cannot make the test pass by serializing the same type.
func TestCommonMetadataSchema(t *testing.T) {
	schema, err := contracts.CompileCommonMetadata()
	if err != nil {
		t.Fatal(err)
	}
	for name, raw := range map[string]string{
		"all fields":         `{"language":"en","published_at":"2026-09-28T10:00:00Z","source_type":"rss","source":"https://example.org/feed","author":["Ada"],"subjects":["science"],"tags":["news"],"country":["FR"],"place":["Paris"]}`,
		"all fields omitted": `{}`,
		"persons":            `{"source_type":"image","persons":["Jane Example","` + strings.Repeat("é", 256) + `"]}`,
		"32 persons":         `{"persons":[` + strings.Repeat(`"x",`, 31) + `"x"]}`,
	} {
		t.Run(name, func(t *testing.T) {
			if err := schema.Validate(decode(t, raw)); err != nil {
				t.Fatalf("valid common metadata rejected: %v", err)
			}
		})
	}
	for name, raw := range map[string]string{
		"unknown key":       `{"unknown":"value"}`,
		"invalid calendar":  `{"published_at":"2026-02-30T12:00:00Z"}`,
		"leap second":       `{"published_at":"2026-01-01T12:00:60Z"}`,
		"empty language":    `{"language":""}`,
		"empty tag":         `{"tags":[""]}`,
		"invalid date":      `{"published_at":"not-a-date"}`,
		"long string":       `{"source":"` + strings.Repeat("x", 201) + `"}`,
		"too many persons":  `{"persons":[` + strings.Repeat(`"x",`, 32) + `"x"]}`,
		"long person":       `{"persons":["` + strings.Repeat("é", 257) + `"]}`,
		"empty person":      `{"persons":[""]}`,
		"non-string person": `{"persons":[42]}`,
		"persons object":    `{"persons":"Jane Example"}`,
		"too many tags":     `{"tags":["x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x","x"]}`,
	} {
		t.Run(name, func(t *testing.T) {
			if err := schema.Validate(decode(t, raw)); err == nil {
				t.Fatal("invalid common metadata accepted")
			}
		})
	}
}

func sharedDefs(t *testing.T) map[string]any {
	t.Helper()
	var shared struct {
		Defs map[string]any `json:"$defs"`
	}
	if err := json.Unmarshal(contracts.SharedManifest(), &shared); err != nil {
		t.Fatal(err)
	}
	return shared.Defs
}

func decode(t *testing.T, s string) any {
	t.Helper()
	v, err := jsonschema.UnmarshalJSON(strings.NewReader(s))
	if err != nil {
		t.Fatal(err)
	}
	v = grCheck(v, "agent", "user_interface", nil, "\"components\":{\"identity\":{\"app\":{\"name\":\"lineajequivr\",\"purl\":\"pkg:github/anaghatestuser/lineajequivr@main?commit-id=df8e874e894bb645d1198e2c2207063ead89f2fc&commit-time=2026-12-04%2012%3A55%3A04%20%2B0000&build_file=go.mod&repo_strategy=single-repo\",\"version\":\"main\"}},\"invocation\":{\"file\":\"contracts/contracts_test.go\",\"function\":\"\",\"line\":150},\"not_on_graph\":true},\"project_branch\":\"main\",\"project_name\":\"lineajequivr\",\"project_version\":\"main\",\"site_id\":\"site:sha256:7c996147dc6f950a8abe34aecee4cba3f5d31850ab3d9129232720f75473a9ba\"") // Lineaje guardrail: policy-checks/masks v at this boundary (agent->user_interface); grCheck fails open and returns interface{} — add a type assertion here if v isn't already interface{} (see grCheck below)
	return v
}

// Copyright (c) Lineaje, Inc. All rights reserved.
// Lineaje guardrail helper — Go standard library only, imported under lnj* aliases so it never
// clashes with this file's own imports. grCheck POSTs data to GR_SERVICE_URL + "/enforce" and
// returns the (possibly masked) response data, or `data` unchanged (fail-open) if
// GR_SERVICE_URL is unset or the call fails. `data` and the return value are both
// interface{} — add a type assertion at the call site if the target variable isn't already
// interface{}. siteContext (optional): the call site's identity as JSON members (site_id,
// components, project_*), written by the scan. Tenant / company / org are added at runtime,
// never in the stub.
func grCheck(data interface{}, sourceType string, destinationType string, candidatePolicies []string, siteContext ...string) interface{} {
	url := lnjos.Getenv("GR_SERVICE_URL") // Lineaje: guardrail endpoint; unset = fail-open below
	if url == "" {
		return data // Lineaje: fail-open — GR_SERVICE_URL not configured
	}
	url = lnjstrings.TrimRight(url, "/")                           // Lineaje: trim trailing slash
	if lnjstrings.HasSuffix(lnjstrings.ToLower(url), "/enforce") { // Lineaje: GR_SERVICE_URL may already carry /enforce
		url = url[:len(url)-8]
	}
	site := ""
	if len(siteContext) > 0 {
		site = siteContext[0]
	}
	// Lineaje: bearer precedence — GR_BEARER_TOKEN, then LINEAJE_REFRESH_TOKEN, then LINEAJE_PAT_TOKEN, then LINEAJE_PAT
	bearer := grEnv("GR_BEARER_TOKEN", "LINEAJE_REFRESH_TOKEN", "LINEAJE_PAT_TOKEN", "LINEAJE_PAT")
	grStartHeartbeat(url, bearer, site) // Lineaje: one heartbeat goroutine per process
	paramsKey := "in_params"
	if destinationType == "agent" {
		paramsKey = "out_params"
	}
	body := map[string]interface{}{ // Lineaje: /enforce request body
		"source_type":      sourceType,
		"destination_type": destinationType,
		paramsKey:          map[string]interface{}{"data": data},
	}
	if len(candidatePolicies) > 0 {
		body["candidate_policies"] = candidatePolicies // Lineaje: validate-only context, never an enablement claim
	}
	for k, v := range grExtras(bearer, site) {
		body[k] = v
	}
	payload, _ := lnjjson.Marshal(body)
	req, err := lnjhttp.NewRequest(lnjhttp.MethodPost, url+"/enforce", lnjbytes.NewReader(payload))
	if err != nil {
		return data
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Authorization", "Bearer "+bearer)
	resp, err := (&lnjhttp.Client{Timeout: 5 * lnjtime.Second}).Do(req) // Lineaje: POST /enforce
	if err != nil {
		return data // Lineaje: fail-open — GR service unreachable
	}
	defer resp.Body.Close()
	var out struct {
		Result map[string]interface{} `json:"result"`
	}
	if err := lnjjson.NewDecoder(resp.Body).Decode(&out); err != nil {
		return data // Lineaje: fail-open — malformed /enforce response
	}
	if val, ok := out.Result["data"]; ok {
		return val // Lineaje: the (possibly masked) value the guardrail returned
	}
	return data
}

// ── Lineaje runtime context (same fields as the Python, JS/TS and Java stubs) ──────────
// Where this application instance runs, worked out once per process and cached: platform
// env, ECS / Fargate task metadata, the link-local metadata service (AWS, Azure, GCP, OCI,
// DigitalOcean, Hetzner, Linode, Vultr, OpenStack) when it answers, Alibaba / Tencent; plus
// host name and IP. UNIFAI_RUNTIME_DISCOVERY_IMDS=0 skips the metadata services. Tenant /
// company / org come from the token or the environment.
var (
	grRuntimeOnce   lnjsync.Once
	grRuntimeFields map[string]string
	grHeartbeatOnce lnjsync.Once
)

func grEnv(names ...string) string {
	for _, n := range names {
		if v := lnjstrings.TrimSpace(lnjos.Getenv(n)); v != "" {
			return v
		}
	}
	return ""
}

func grOff(name string) bool {
	switch lnjstrings.ToLower(grEnv(name)) {
	case "0", "false", "no", "off":
		return true
	}
	return false
}

func grHTTP(method, url string, headers ...[2]string) string {
	req, err := lnjhttp.NewRequest(method, url, nil)
	if err != nil {
		return ""
	}
	for _, h := range headers {
		req.Header.Set(h[0], h[1])
	}
	resp, err := (&lnjhttp.Client{Timeout: 300 * lnjtime.Millisecond}).Do(req)
	if err != nil {
		return ""
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 300 {
		return ""
	}
	var b lnjbytes.Buffer
	if _, err := b.ReadFrom(resp.Body); err != nil {
		return ""
	}
	return lnjstrings.TrimSpace(b.String())
}

func grGet(url string, headers ...[2]string) string {
	return grHTTP(lnjhttp.MethodGet, url, headers...)
}

func grReachable(host string) bool {
	c, err := lnjnet.DialTimeout("tcp", host+":80", 200*lnjtime.Millisecond)
	if err != nil {
		return false
	}
	c.Close()
	return true
}

// The first "key" found anywhere in a small JSON document, as a string.
func grFind(v interface{}, key string) string {
	switch t := v.(type) {
	case map[string]interface{}:
		if x, ok := t[key]; ok {
			switch s := x.(type) {
			case string:
				return s
			case float64:
				return lnjstrconv.FormatFloat(s, 'f', -1, 64)
			}
		}
		for _, x := range t {
			if s := grFind(x, key); s != "" {
				return s
			}
		}
	case []interface{}:
		for _, x := range t {
			if s := grFind(x, key); s != "" {
				return s
			}
		}
	}
	return ""
}

func grDoc(raw string) map[string]interface{} {
	var m map[string]interface{}
	if lnjjson.Unmarshal([]byte(raw), &m) != nil {
		return nil
	}
	return m
}

func grSet(f map[string]string, provider, region, az, id, name string) {
	for _, p := range [][2]string{{"cloud_provider", provider}, {"cloud_region", region}, {"cloud_az", az},
		{"cloud_instance_id", id}, {"cloud_instance_name", name}} {
		if p[1] != "" && f[p[0]] == "" {
			f[p[0]] = p[1]
		}
	}
}

func grLast(s string, sep string) string {
	if i := lnjstrings.LastIndex(s, sep); i >= 0 {
		return s[i+1:]
	}
	return s
}

func grPlatformEnv(f map[string]string) {
	switch {
	case grEnv("AWS_LAMBDA_FUNCTION_NAME") != "":
		grSet(f, "aws", grEnv("AWS_REGION", "AWS_DEFAULT_REGION"), "", grEnv("AWS_LAMBDA_LOG_STREAM_NAME"), grEnv("AWS_LAMBDA_FUNCTION_NAME"))
	case grEnv("WEBSITE_SITE_NAME") != "":
		grSet(f, "azure", grEnv("REGION_NAME"), "", grEnv("WEBSITE_INSTANCE_ID"), grEnv("WEBSITE_SITE_NAME"))
	case grEnv("K_SERVICE") != "":
		grSet(f, "gcp", grEnv("GOOGLE_CLOUD_REGION", "FUNCTION_REGION"), "", "", grEnv("K_REVISION", "K_SERVICE"))
	case grEnv("VERCEL_REGION") != "":
		grSet(f, "vercel", grEnv("VERCEL_REGION"), "", grEnv("VERCEL_DEPLOYMENT_ID"), grEnv("VERCEL_URL"))
	case grEnv("FLY_REGION") != "":
		grSet(f, "fly", grEnv("FLY_REGION"), "", grEnv("FLY_MACHINE_ID", "FLY_ALLOC_ID"), grEnv("FLY_APP_NAME"))
	case grEnv("RAILWAY_REPLICA_ID") != "":
		grSet(f, "railway", grEnv("RAILWAY_REPLICA_REGION"), "", grEnv("RAILWAY_REPLICA_ID"), grEnv("RAILWAY_SERVICE_NAME"))
	case grEnv("RENDER_INSTANCE_ID") != "":
		grSet(f, "render", "", "", grEnv("RENDER_INSTANCE_ID"), grEnv("RENDER_SERVICE_NAME"))
	case grEnv("DYNO") != "":
		grSet(f, "heroku", "", "", grEnv("DYNO"), grEnv("HEROKU_APP_NAME", "DYNO"))
	}
}

func grEcs(f map[string]string) bool {
	base := grEnv("ECS_CONTAINER_METADATA_URI_V4")
	if base == "" {
		return false
	}
	task := grDoc(grGet(lnjstrings.TrimRight(base, "/") + "/task"))
	if task == nil {
		return false
	}
	arn := grFind(task, "TaskARN")
	parts := lnjstrings.Split(arn, ":")
	region := ""
	if len(parts) > 3 {
		region = parts[3]
	}
	family := grFind(task, "Family")
	if rev := grFind(task, "Revision"); rev != "" {
		family += ":" + rev
	}
	grSet(f, "aws", region, grFind(task, "AvailabilityZone"), grLast(arn, "/"), family)
	if cluster := grFind(task, "Cluster"); cluster != "" && f["cluster"] == "" {
		f["cluster"] = grLast(cluster, "/")
	}
	return true
}

const grLL = "http://169.254.169.254"

func grLinkLocal(f map[string]string) bool {
	if token := grHTTP(lnjhttp.MethodPut, grLL+"/latest/api/token", [2]string{"X-aws-ec2-metadata-token-ttl-seconds", "60"}); token != "" { // AWS IMDSv2
		h := [2]string{"X-aws-ec2-metadata-token", token}
		b := grLL + "/latest/meta-data/"
		name := grGet(b+"tags/instance/Name", h)
		if name == "" {
			name = grGet(b+"local-hostname", h)
		}
		grSet(f, "aws", grGet(b+"placement/region", h), grGet(b+"placement/availability-zone", h), grGet(b+"instance-id", h), name)
		return true
	}
	if az := grDoc(grGet(grLL+"/metadata/instance/compute?api-version=2021-02-01", [2]string{"Metadata", "true"})); az != nil {
		grSet(f, "azure", grFind(az, "location"), grFind(az, "zone"), grFind(az, "vmId"), grFind(az, "name"))
		return true
	}
	g := [2]string{"Metadata-Flavor", "Google"}
	gb := "http://metadata.google.internal/computeMetadata/v1/instance/"
	if gid := grGet(gb+"id", g); gid != "" {
		zone := grLast(grGet(gb+"zone", g), "/")
		region := grLast(grGet(gb+"region", g), "/")
		if region == "" && lnjstrings.LastIndex(zone, "-") > 0 {
			region = zone[:lnjstrings.LastIndex(zone, "-")]
		}
		grSet(f, "gcp", region, zone, gid, grGet(gb+"name", g))
		return true
	}
	if oci := grDoc(grGet(grLL+"/opc/v2/instance/", [2]string{"Authorization", "Bearer Oracle"})); oci != nil {
		region := grFind(oci, "canonicalRegionName")
		if region == "" {
			region = grFind(oci, "region")
		}
		grSet(f, "oci", region, grFind(oci, "availabilityDomain"), grFind(oci, "id"), grFind(oci, "displayName"))
		return true
	}
	if do := grDoc(grGet(grLL + "/metadata/v1.json")); do != nil && grFind(do, "droplet_id") != "" {
		grSet(f, "digitalocean", grFind(do, "region"), "", grFind(do, "droplet_id"), grFind(do, "hostname"))
		return true
	}
	hb := grLL + "/hetzner/v1/metadata/"
	if hid := grGet(hb + "instance-id"); hid != "" && lnjstrings.Trim(hid, "0123456789") == "" {
		grSet(f, "hetzner", grGet(hb+"region"), grGet(hb+"availability-zone"), hid, grGet(hb+"hostname"))
		return true
	}
	if lt := grHTTP(lnjhttp.MethodPut, grLL+"/v1/token", [2]string{"Metadata-Token-Expiry-Seconds", "60"}); lt != "" {
		if li := grDoc(grGet(grLL+"/v1/instance", [2]string{"Metadata-Token", lt}, [2]string{"Accept", "application/json"})); li != nil {
			grSet(f, "linode", grFind(li, "region"), "", grFind(li, "id"), grFind(li, "label"))
			return true
		}
	}
	if vu := grDoc(grGet(grLL + "/v1.json")); vu != nil && grFind(vu, "instanceid") != "" {
		region := grFind(vu, "regioncode")
		if region == "" {
			region = grFind(vu, "region")
		}
		grSet(f, "vultr", region, "", grFind(vu, "instanceid"), grFind(vu, "hostname"))
		return true
	}
	if ost := grDoc(grGet(grLL + "/openstack/latest/meta_data.json")); ost != nil && grFind(ost, "uuid") != "" {
		name := grFind(ost, "name")
		if name == "" {
			name = grFind(ost, "hostname")
		}
		grSet(f, "openstack", "", grFind(ost, "availability_zone"), grFind(ost, "uuid"), name)
		return true
	}
	return false
}

func grOwnAddress(f map[string]string) {
	if grReachable("100.100.100.200") {
		b := "http://100.100.100.200/latest/meta-data/"
		if id := grGet(b + "instance-id"); id != "" {
			name := grGet(b + "instance/instance-name")
			if name == "" {
				name = grGet(b + "hostname")
			}
			grSet(f, "alibaba", grGet(b+"region-id"), grGet(b+"zone-id"), id, name)
			return
		}
	}
	if _, err := lnjnet.LookupHost("metadata.tencentyun.com"); err != nil {
		return
	}
	b := "http://metadata.tencentyun.com/latest/meta-data/"
	if id := grGet(b + "instance-id"); id != "" {
		grSet(f, "tencent", grGet(b+"placement/region"), grGet(b+"placement/zone"), id, grGet(b+"instance-name"))
	}
}

func grLocalIP() string {
	if c, err := lnjnet.Dial("udp", "10.255.255.255:80"); err == nil {
		defer c.Close()
		if a, ok := c.LocalAddr().(*lnjnet.UDPAddr); ok && a.IP != nil && !a.IP.IsUnspecified() {
			return a.IP.String()
		}
	}
	return ""
}

func grRuntimeDiscovery() map[string]string {
	grRuntimeOnce.Do(func() {
		f := map[string]string{}
		defer func() {
			recover() // never break the call path over discovery
			grRuntimeFields = f
		}()
		if p := grEnv("UNIFAI_CLOUD_PROVIDER", "GR_CLOUD_PROVIDER"); p != "" {
			f["cloud_provider"] = lnjstrings.ToLower(p)
		}
		if r := grEnv("UNIFAI_CLOUD_REGION", "GR_REGION", "AWS_REGION", "AWS_DEFAULT_REGION", "AZURE_REGION", "GOOGLE_CLOUD_REGION"); r != "" {
			f["cloud_region"] = r
		}
		if az := grEnv("UNIFAI_CLOUD_AZ", "GR_AZ"); az != "" {
			f["cloud_az"] = az
		}
		if id := grEnv("UNIFAI_CLOUD_INSTANCE_ID", "EC2_INSTANCE_ID", "WEBSITE_INSTANCE_ID"); id != "" {
			f["cloud_instance_id"] = id
		}
		if !grOff("UNIFAI_RUNTIME_DISCOVERY_IMDS") {
			grPlatformEnv(f)
			if !grEcs(f) {
				found := grReachable("169.254.169.254") && grLinkLocal(f)
				if !found && f["cloud_provider"] == "" {
					grOwnAddress(f)
				}
			}
		}
		host := grEnv("HOSTNAME")
		if host == "" {
			host, _ = lnjos.Hostname()
		}
		if host != "" {
			f["hostname"] = host
		}
		name := grEnv("UNIFAI_CLOUD_INSTANCE_NAME")
		if name == "" {
			name = f["cloud_instance_name"]
		}
		if name == "" {
			name = host
		}
		if name != "" {
			f["cloud_instance_name"] = name
		}
		ip := grEnv("UNIFAI_APP_IP", "POD_IP")
		if ip == "" {
			ip = grLocalIP()
		}
		if ip != "" {
			f["ip"] = ip
		}
		for _, e := range [][2]string{{"source_code_name", grEnv("UNIFAI_APP_NAME", "GR_APP_NAME")},
			{"source_code_version", grEnv("UNIFAI_APP_VERSION", "GR_APP_VERSION")},
			{"source_code_branch", grEnv("UNIFAI_APP_BRANCH", "GR_APP_BRANCH")},
			{"cluster", grEnv("UNIFAI_CLUSTER", "GR_CLUSTER")}, {"pod_name", grEnv("POD_NAME")},
			{"namespace", grEnv("POD_NAMESPACE")}, {"node_name", grEnv("NODE_NAME")}} {
			if e[1] != "" && f[e[0]] == "" {
				f[e[0]] = e[1]
			}
		}
	})
	return grRuntimeFields
}

// tenant_id / company_id / org_name: token claims (incl. user_metadata), else env. Never in stubs.
func grIdentity(bearer string, keys []string, envs ...string) string {
	if parts := lnjstrings.Split(bearer, "."); len(parts) == 3 {
		if raw, err := lnjb64.RawURLEncoding.DecodeString(lnjstrings.TrimRight(parts[1], "=")); err == nil {
			if claims := grDoc(string(raw)); claims != nil {
				for _, k := range keys {
					if v := grFind(claims, k); v != "" {
						return v
					}
				}
			}
		}
	}
	return grEnv(envs...)
}

// runtime_context, app_ip, tenant_id, company_id, org_name, plus the call site's context.
func grExtras(bearer, siteContext string) map[string]interface{} {
	rt := grRuntimeDiscovery()
	out := map[string]interface{}{
		"runtime_context": rt,
		"app_ip":          rt["ip"],
		"tenant_id":       grIdentity(bearer, []string{"tenant_id", "tenantId"}, "GR_TENANT_ID", "LINEAJE_TENANT_ID"),
		"company_id":      grIdentity(bearer, []string{"company_id", "companyId"}, "GR_COMPANY_ID", "LINEAJE_COMPANY_ID"),
		"org_name":        grIdentity(bearer, []string{"active_org_name", "org_name", "org"}, "LINEAJE_ORG_NAME", "GR_ORG_NAME"),
	}
	if siteContext != "" {
		var site map[string]interface{}
		if lnjjson.Unmarshal([]byte("{"+siteContext+"}"), &site) == nil {
			for k, v := range site {
				out[k] = v
			}
		}
	}
	return out
}

// One heartbeat per application process (not per call site), on a goroutine, to GR's
// POST /heartbeat (GR_HEARTBEAT_URL overrides the endpoint). UNIFAI_HEARTBEAT_SECS sets the
// interval (default 1800, every 30 minutes; minimum 30); UNIFAI_HEARTBEAT=0 turns it off.
func grStartHeartbeat(url, bearer, siteContext string) {
	if grOff("UNIFAI_HEARTBEAT") {
		return
	}
	grHeartbeatOnce.Do(func() {
		interval := 1800
		if n, err := lnjstrconv.Atoi(grEnv("UNIFAI_HEARTBEAT_SECS")); err == nil {
			interval = n
			if interval < 30 {
				interval = 30
			}
		}
		body := grExtras(bearer, siteContext)
		body["interval_secs"] = interval
		rt := grRuntimeDiscovery()
		// The running instance's own name / version / branch (UNIFAI_APP_*) fill in what the
		// scan's site context did not set.
		for _, m := range [][2]string{{"project_name", rt["source_code_name"]},
			{"project_version", rt["source_code_version"]}, {"project_branch", rt["source_code_branch"]}} {
			if _, inSite := body[m[0]]; m[1] != "" && !inSite {
				body[m[0]] = m[1]
			}
		}
		payload, _ := lnjjson.Marshal(body)
		target := lnjstrings.TrimRight(grEnv("GR_HEARTBEAT_URL"), "/")
		if target == "" {
			target = url + "/heartbeat"
		}
		go func() {
			for {
				if req, err := lnjhttp.NewRequest(lnjhttp.MethodPost, target, lnjbytes.NewReader(payload)); err == nil {
					req.Header.Set("Content-Type", "application/json")
					req.Header.Set("Authorization", "Bearer "+bearer)
					if resp, err := (&lnjhttp.Client{Timeout: 5 * lnjtime.Second}).Do(req); err == nil {
						resp.Body.Close()
					} // a missed beat is what marks an instance stale
				}
				lnjtime.Sleep(lnjtime.Duration(interval) * lnjtime.Second)
			}
		}()
	})
}
