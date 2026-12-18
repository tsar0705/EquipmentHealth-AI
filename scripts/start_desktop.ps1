# Build Release and launch the native C# .NET 10 WPF desktop application
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$SlnPath = Join-Path $RepoRoot "desktop\EquipmentHealthAI.sln"
$ProjPath = Join-Path $RepoRoot "desktop\src\EquipmentHealthAI.Wpf\EquipmentHealthAI.Wpf.csproj"

dotnet restore $SlnPath
dotnet build $SlnPath --no-restore -c Release
dotnet run --project $ProjPath -c Release --no-build
