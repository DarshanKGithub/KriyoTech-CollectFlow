$features = @("settings", "reports", "notifications", "onboarding", "billing", "documents")
$subdirs = @("components", "hooks", "services", "types", "utils")

foreach ($feature in $features) {
    foreach ($subdir in $subdirs) {
        $path = "Frontend/src/features/$feature/$subdir"
        if (-not (Test-Path $path)) {
            New-Item -ItemType Directory -Path $path | Out-Null
            Write-Host "Created: $path"
        }
    }
}