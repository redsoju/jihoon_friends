import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(92);
Config.setOverwriteOutput(true);
// 오디오를 AAC 로, 화질은 CRF 18 정도
Config.setCrf(18);
