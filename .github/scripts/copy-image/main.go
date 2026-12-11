package main

import (
	"context"
	"errors"
	"fmt"
	"os"
	"time"

	lpkgo "github.com/lib-x/lzc-toolkit-go"
	"github.com/lib-x/lzc-toolkit-go/appstore"
	"github.com/lib-x/lzc-toolkit-go/auth"
)

func copyImage(ctx context.Context, source string) (string, error) {
	client, err := appstore.NewPAT(appstore.Options{
		Token: auth.EnvironmentToken{Name: "LZC_API_TOKEN"},
	})
	if err != nil {
		return "", err
	}

	started := false
	fmt.Fprintln(os.Stderr, "Requesting LazyCat copy for", source)
	result, err := client.CopyImage(ctx, appstore.CopyImageRequest{
		Image: source, Platform: "amd64", Timeout: 8 * time.Minute,
		OnProgress: func(progress appstore.CopyProgress) {
			if !started && len(progress.Layers) > 0 {
				started = true
				fmt.Fprintln(os.Stderr, "LazyCat reported layers for", source)
			}
		},
	})
	if err != nil {
		return "", err
	}
	if !result.Progress.Finished || result.SourceImage != source || result.Platform != "amd64" {
		return "", errors.New("unexpected LazyCat image copy result")
	}
	return result.LazyCatImage, nil
}

func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: copy-image <pinned-source-image>")
		os.Exit(2)
	}
	image, err := copyImage(context.Background(), os.Args[1])
	if err != nil {
		var apiError *lpkgo.Error
		if errors.As(err, &apiError) {
			fmt.Fprintf(os.Stderr, "LazyCat API operation %s, HTTP status %d\n", apiError.Op, apiError.StatusCode)
		}
		fmt.Fprintf(os.Stderr, "LazyCat image copy failed for %s: %v\n", os.Args[1], err)
		os.Exit(1)
	}
	fmt.Println(image)
}
